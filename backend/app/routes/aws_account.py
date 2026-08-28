from flask import Blueprint, request, jsonify
from app.models import db, AwsAccount, User
from app.routes.auth import jwt_required
from app.services.crypto_utils import encrypt_value, decrypt_value, mask_access_key
from app.services.aws_service import test_aws_credentials

aws_bp = Blueprint('aws_account', __name__, url_prefix='/api/aws-account')

@aws_bp.route('', methods=['GET'])
@jwt_required
def get_aws_account(current_user: User):
    """Retrieve connected AWS account metadata (masked key only, never plaintext secret)."""
    account = AwsAccount.query.filter_by(user_id=current_user.id).first()
    if not account:
        return jsonify({
            'connected': False,
            'account': None
        }), 200

    return jsonify({
        'connected': True,
        'account': account.to_dict()
    }), 200


@aws_bp.route('', methods=['POST'])
@jwt_required
def save_aws_account(current_user: User):
    """Save or update encrypted AWS credentials."""
    data = request.get_json() or {}
    account_name = data.get('account_name', 'My AWS Account').strip()
    region = data.get('region', 'us-east-1').strip()
    access_key = data.get('access_key', '').strip()
    secret_key = data.get('secret_key', '').strip()

    if not access_key or not secret_key:
        return jsonify({'error': 'Both AWS Access Key ID and Secret Access Key are required'}), 400

    # Optional quick validation
    test_result = test_aws_credentials(access_key, secret_key, region)
    if not test_result.get('success', False):
        return jsonify({
            'error': f"AWS credential verification failed: {test_result.get('message')}"
        }), 400

    # Encrypt credentials at rest
    enc_access = encrypt_value(access_key)
    enc_secret = encrypt_value(secret_key)
    hint = mask_access_key(access_key)

    # Check for existing account for user
    account = AwsAccount.query.filter_by(user_id=current_user.id).first()
    if not account:
        account = AwsAccount(
            user_id=current_user.id,
            account_name=account_name or 'My AWS Account',
            region=region,
            encrypted_access_key=enc_access,
            encrypted_secret_key=enc_secret,
            key_hint=hint,
            is_active=True
        )
        db.session.add(account)
    else:
        account.account_name = account_name or account.account_name
        account.region = region
        account.encrypted_access_key = enc_access
        account.encrypted_secret_key = enc_secret
        account.key_hint = hint
        account.is_active = True

    db.session.commit()

    return jsonify({
        'message': 'AWS credentials connected and encrypted successfully',
        'account': account.to_dict(),
        'test_result': test_result
    }), 200


@aws_bp.route('', methods=['DELETE'])
@jwt_required
def delete_aws_account(current_user: User):
    """Disconnect and remove stored AWS credentials."""
    account = AwsAccount.query.filter_by(user_id=current_user.id).first()
    if not account:
        return jsonify({'error': 'No connected AWS account found'}), 404

    db.session.delete(account)
    db.session.commit()

    return jsonify({'message': 'AWS account disconnected successfully'}), 200


@aws_bp.route('/test', methods=['POST'])
@jwt_required
def test_connection(current_user: User):
    """Test AWS credentials without saving (or test existing saved credentials)."""
    data = request.get_json() or {}
    access_key = data.get('access_key', '').strip()
    secret_key = data.get('secret_key', '').strip()
    region = data.get('region', 'us-east-1').strip()

    if not access_key or not secret_key:
        # Fallback to saved credentials
        account = AwsAccount.query.filter_by(user_id=current_user.id).first()
        if not account:
            return jsonify({'error': 'No credentials provided and no saved account found'}), 400
        access_key = decrypt_value(account.encrypted_access_key)
        secret_key = decrypt_value(account.encrypted_secret_key)
        region = account.region

    result = test_aws_credentials(access_key, secret_key, region)
    return jsonify(result), (200 if result.get('success') else 400)
