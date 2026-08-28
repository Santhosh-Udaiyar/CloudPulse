from flask import Blueprint, request, jsonify
from app.models import db, AlertLog, User
from app.routes.auth import jwt_required

alerts_bp = Blueprint('alerts', __name__, url_prefix='/api/alerts')

@alerts_bp.route('', methods=['GET'])
@jwt_required
def list_alerts(current_user: User):
    """Retrieve history of triggered alerts for the authenticated user."""
    limit = int(request.args.get('limit', 50))
    alerts = AlertLog.query.filter_by(user_id=current_user.id)\
        .order_by(AlertLog.sent_at.desc())\
        .limit(limit)\
        .all()

    return jsonify({
        'count': len(alerts),
        'alerts': [a.to_dict() for a in alerts]
    }), 200


@alerts_bp.route('/clear', methods=['DELETE'])
@jwt_required
def clear_alerts(current_user: User):
    """Clear all alert history records for the current user."""
    AlertLog.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return jsonify({'message': 'Alert history cleared successfully'}), 200
