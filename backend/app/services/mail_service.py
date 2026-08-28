import logging
from flask import current_app
from flask_mail import Mail, Message

mail = Mail()
logger = logging.getLogger(__name__)

def send_threshold_alert_email(
    to_email: str,
    metric_type: str,
    observed_val: float,
    threshold_val: float,
    operator: str,
    account_name: str = "AWS Account"
) -> bool:
    """
    Sends an alert notification email when a cloud usage or cost threshold is breached.
    Falls back cleanly to console log if SMTP is unreachable or configured in mock mode.
    """
    metric_labels = {
        'cost_monthly': 'Monthly Estimated Cost ($)',
        'cost_hourly': 'Hourly Estimated Cost ($)',
        'ec2_running_count': 'Running EC2 Instances',
        's3_storage_gb': 'S3 Storage Size (GB)',
        'lambda_count': 'Lambda Functions Count'
    }
    metric_display = metric_labels.get(metric_type, metric_type)
    op_display = "exceeded (≥)" if operator in ('gt', 'gte') else "crossed"

    subject = f"[CloudPulse Alert] Threshold Breached for {metric_display}"
    body = f"""
Hello,

This is an automated alert from CloudPulse Cloud Resource & Cost Monitor.

A usage threshold has been crossed for your monitored AWS account:
--------------------------------------------------
AWS Account:      {account_name}
Metric:           {metric_display}
Condition:        {op_display} {threshold_val}
Observed Value:   {observed_val}
--------------------------------------------------

Please log in to your CloudPulse dashboard to review active resources, instance breakdown, and historical trends:
http://localhost:5000/dashboard.html

Best regards,
CloudPulse Monitoring Engine
"""

    # In dev/console mode or if email suppression is on, log to console safely
    try:
        print(f"\n[EMAIL DISPATCH] To: {to_email} | Subject: {subject}\n{body}\n")
    except Exception:
        pass

    try:
        if current_app.config.get('MAIL_SUPPRESS_SEND', False):
            return True

        msg = Message(
            subject=subject,
            recipients=[to_email],
            body=body,
            sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'alerts@cloudpulse.local')
        )
        mail.send(msg)
        return True
    except Exception as e:
        logger.warning(f"Flask-Mail delivery failed (logged to console): {e}")
        return False
