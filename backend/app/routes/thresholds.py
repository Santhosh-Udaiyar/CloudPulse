from flask import Blueprint, request, jsonify
from app.models import db, Threshold, User
from app.routes.auth import jwt_required

thresholds_bp = Blueprint('thresholds', __name__, url_prefix='/api/thresholds')

VALID_METRICS = ['cost_monthly', 'cost_hourly', 'ec2_running_count', 's3_storage_gb', 'lambda_count']
VALID_OPERATORS = ['gt', 'gte']

@thresholds_bp.route('', methods=['GET'])
@jwt_required
def list_thresholds(current_user: User):
    """List all thresholds configured for the current user."""
    thresholds = Threshold.query.filter_by(user_id=current_user.id).order_by(Threshold.created_at.desc()).all()
    return jsonify({
        'thresholds': [t.to_dict() for t in thresholds]
    }), 200


@thresholds_bp.route('', methods=['POST'])
@jwt_required
def create_threshold(current_user: User):
    """Create a new resource or cost alert threshold."""
    data = request.get_json() or {}
    metric_type = data.get('metric_type', '').strip()
    operator = data.get('operator', 'gte').strip().lower()
    threshold_value = data.get('threshold_value')
    notification_email = data.get('notification_email', '').strip() or current_user.email

    if metric_type not in VALID_METRICS:
        return jsonify({'error': f"Invalid metric_type. Valid values: {', '.join(VALID_METRICS)}"}), 400

    if operator not in VALID_OPERATORS:
        return jsonify({'error': f"Invalid operator. Valid values: {', '.join(VALID_OPERATORS)}"}), 400

    try:
        threshold_value = float(threshold_value)
        if threshold_value < 0:
            return jsonify({'error': 'Threshold value must be positive'}), 400
    except (TypeError, ValueError):
        return jsonify({'error': 'Threshold value must be a valid number'}), 400

    threshold = Threshold(
        user_id=current_user.id,
        metric_type=metric_type,
        operator=operator,
        threshold_value=threshold_value,
        notification_email=notification_email,
        is_active=True
    )
    db.session.add(threshold)
    db.session.commit()

    return jsonify({
        'message': 'Threshold created successfully',
        'threshold': threshold.to_dict()
    }), 201


@thresholds_bp.route('/<int:threshold_id>', methods=['DELETE'])
@jwt_required
def delete_threshold(current_user: User, threshold_id: int):
    """Delete a threshold by ID."""
    threshold = Threshold.query.filter_by(id=threshold_id, user_id=current_user.id).first()
    if not threshold:
        return jsonify({'error': 'Threshold not found'}), 404

    db.session.delete(threshold)
    db.session.commit()

    return jsonify({'message': 'Threshold deleted successfully'}), 200


@thresholds_bp.route('/<int:threshold_id>/toggle', methods=['PATCH'])
@jwt_required
def toggle_threshold(current_user: User, threshold_id: int):
    """Toggle active/inactive status of a threshold."""
    threshold = Threshold.query.filter_by(id=threshold_id, user_id=current_user.id).first()
    if not threshold:
        return jsonify({'error': 'Threshold not found'}), 404

    threshold.is_active = not threshold.is_active
    db.session.commit()

    return jsonify({
        'message': f"Threshold {'enabled' if threshold.is_active else 'disabled'}",
        'threshold': threshold.to_dict()
    }), 200
