import json
import logging
from datetime import datetime
from app.models import db, AwsAccount, UsageSnapshot, Threshold, AlertLog, User
from app.services.crypto_utils import decrypt_value
from app.services.aws_service import fetch_all_aws_metrics
from app.services.cost_estimator import estimate_total_cost
from app.services.mail_service import send_threshold_alert_email

logger = logging.getLogger(__name__)

def check_and_trigger_thresholds(user_id: int, snapshot: UsageSnapshot, account: AwsAccount, app=None):
    """
    Evaluates current snapshot against user's active threshold definitions.
    Generates AlertLog records and dispatches email notifications.
    """
    thresholds = Threshold.query.filter_by(user_id=user_id, is_active=True).all()
    user = User.query.get(user_id)
    user_email = user.email if user else "user@cloudpulse.local"

    for th in thresholds:
        observed_val = 0.0
        if th.metric_type == 'cost_monthly':
            observed_val = snapshot.estimated_cost_monthly
        elif th.metric_type == 'cost_hourly':
            observed_val = snapshot.estimated_cost_hourly
        elif th.metric_type == 'ec2_running_count':
            observed_val = float(snapshot.ec2_running_count)
        elif th.metric_type == 's3_storage_gb':
            observed_val = float(snapshot.s3_total_size_gb)
        elif th.metric_type == 'lambda_count':
            observed_val = float(snapshot.lambda_function_count)

        is_breached = False
        if th.operator == 'gt' and observed_val > th.threshold_value:
            is_breached = True
        elif th.operator == 'gte' and observed_val >= th.threshold_value:
            is_breached = True

        if is_breached:
            msg = f"Alert: {th.metric_type} reached {observed_val}, crossing threshold {th.threshold_value}"
            target_email = th.notification_email if th.notification_email else user_email
            
            # Send notification
            email_sent = False
            try:
                email_sent = send_threshold_alert_email(
                    to_email=target_email,
                    metric_type=th.metric_type,
                    observed_val=observed_val,
                    threshold_val=th.threshold_value,
                    operator=th.operator,
                    account_name=account.account_name
                )
            except Exception as e:
                logger.error(f"Error sending alert email: {e}")

            # Record in AlertLog
            alert = AlertLog(
                user_id=user_id,
                threshold_id=th.id,
                metric_type=th.metric_type,
                observed_value=observed_val,
                threshold_value=th.threshold_value,
                message=msg,
                sent_at=datetime.utcnow(),
                status='sent' if email_sent else 'logged'
            )
            db.session.add(alert)


def poll_account_usage(account: AwsAccount, app=None) -> UsageSnapshot:
    """
    Executes a single polling cycle for an AWS account:
    1. Decrypts credentials in memory
    2. Fetches EC2, S3, and Lambda metrics
    3. Calculates estimated costs
    4. Writes snapshot & checks thresholds
    """
    try:
        access_key = decrypt_value(account.encrypted_access_key)
        secret_key = decrypt_value(account.encrypted_secret_key)
    except Exception as e:
        account.last_poll_status = 'FAILED'
        account.last_poll_error = f"Credential decryption failed: {str(e)}"
        account.last_polled_at = datetime.utcnow()
        db.session.commit()
        raise e

    # Fetch AWS Telemetry
    aws_data = fetch_all_aws_metrics(access_key, secret_key, account.region)

    ec2_data = aws_data.get('ec2', {})
    s3_data = aws_data.get('s3', {})
    lambda_data = aws_data.get('lambda', {})
    is_demo = aws_data.get('is_demo', False)

    # Cost Estimation
    cost_data = estimate_total_cost(
        instances=ec2_data.get('instances', []),
        storage_gb=s3_data.get('total_size_gb', 0.0),
        lambda_invocations=lambda_data.get('invocations_estimate', 0)
    )

    # Save Snapshot
    snapshot = UsageSnapshot(
        user_id=account.user_id,
        aws_account_id=account.id,
        timestamp=datetime.utcnow(),
        ec2_running_count=ec2_data.get('running_count', 0),
        ec2_total_count=ec2_data.get('total_count', 0),
        ec2_details_json=json.dumps(ec2_data.get('instances', [])),
        s3_bucket_count=s3_data.get('bucket_count', 0),
        s3_total_size_bytes=s3_data.get('total_size_bytes', 0),
        s3_total_size_gb=s3_data.get('total_size_gb', 0.0),
        lambda_function_count=lambda_data.get('function_count', 0),
        lambda_invocations_estimate=lambda_data.get('invocations_estimate', 0),
        estimated_cost_hourly=cost_data.get('hourly', 0.0),
        estimated_cost_monthly=cost_data.get('monthly', 0.0),
        is_demo_data=is_demo
    )
    db.session.add(snapshot)

    # Update Account status
    account.last_polled_at = datetime.utcnow()
    account.last_poll_status = 'DEMO' if is_demo else 'SUCCESS'
    account.last_poll_error = None

    db.session.flush()

    # Threshold & Alert Evaluation
    check_and_trigger_thresholds(account.user_id, snapshot, account, app=app)
    db.session.commit()

    return snapshot


def poll_all_active_accounts(app):
    """
    APScheduler job target: iterates through all active AWS accounts across users.
    """
    with app.app_context():
        accounts = AwsAccount.query.filter_by(is_active=True).all()
        logger.info(f"[POLLER] Starting scheduled polling cycle for {len(accounts)} AWS accounts.")
        for acc in accounts:
            try:
                poll_account_usage(acc, app=app)
            except Exception as e:
                logger.error(f"[POLLER] Error polling account ID {acc.id}: {e}")
