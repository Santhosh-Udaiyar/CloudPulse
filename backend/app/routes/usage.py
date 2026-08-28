from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, current_app
from app.models import db, AwsAccount, UsageSnapshot, User
from app.routes.auth import jwt_required
from app.services.poller import poll_account_usage

usage_bp = Blueprint('usage', __name__, url_prefix='/api/usage')

@usage_bp.route('/refresh', methods=['POST'])
@jwt_required
def refresh_usage(current_user: User):
    """Trigger an immediate poll for the authenticated user's AWS account."""
    account = AwsAccount.query.filter_by(user_id=current_user.id, is_active=True).first()
    if not account:
        return jsonify({'error': 'No active AWS account connected. Please connect one in Settings.'}), 400

    try:
        snapshot = poll_account_usage(account, app=current_app)
        return jsonify({
            'message': 'Usage telemetry refreshed successfully',
            'snapshot': snapshot.to_dict(),
            'account': account.to_dict()
        }), 200
    except Exception as e:
        return jsonify({
            'error': f"Failed to poll AWS resources: {str(e)}"
        }), 500


@usage_bp.route('/summary', methods=['GET'])
@jwt_required
def get_usage_summary(current_user: User):
    """Retrieve the latest usage snapshot, cost estimate, and account status."""
    account = AwsAccount.query.filter_by(user_id=current_user.id).first()
    if not account:
        return jsonify({
            'connected': False,
            'latest_snapshot': None
        }), 200

    latest_snapshot = UsageSnapshot.query.filter_by(user_id=current_user.id)\
        .order_by(UsageSnapshot.timestamp.desc())\
        .first()

    return jsonify({
        'connected': True,
        'account': account.to_dict(),
        'latest_snapshot': latest_snapshot.to_dict() if latest_snapshot else None
    }), 200


@usage_bp.route('/snapshots', methods=['GET'])
@jwt_required
def get_snapshots(current_user: User):
    """
    Retrieve historical snapshots for Chart.js trend rendering.
    Supports query param ?range=24h|7d|30d|all (default: 7d).
    """
    time_range = request.args.get('range', '7d').lower()
    now = datetime.utcnow()

    query = UsageSnapshot.query.filter_by(user_id=current_user.id)

    if time_range == '24h':
        since = now - timedelta(hours=24)
        query = query.filter(UsageSnapshot.timestamp >= since)
    elif time_range == '7d':
        since = now - timedelta(days=7)
        query = query.filter(UsageSnapshot.timestamp >= since)
    elif time_range == '30d':
        since = now - timedelta(days=30)
        query = query.filter(UsageSnapshot.timestamp >= since)

    snapshots = query.order_by(UsageSnapshot.timestamp.asc()).all()

    return jsonify({
        'range': time_range,
        'count': len(snapshots),
        'snapshots': [s.to_dict() for s in snapshots]
    }), 200
