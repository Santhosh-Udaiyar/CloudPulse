from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    aws_accounts = db.relationship('AwsAccount', backref='user', lazy=True, cascade="all, delete-orphan")
    snapshots = db.relationship('UsageSnapshot', backref='user', lazy=True, cascade="all, delete-orphan")
    thresholds = db.relationship('Threshold', backref='user', lazy=True, cascade="all, delete-orphan")
    alerts = db.relationship('AlertLog', backref='user', lazy=True, cascade="all, delete-orphan")

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class AwsAccount(db.Model):
    __tablename__ = 'aws_accounts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    account_name = db.Column(db.String(100), nullable=False, default='Default AWS Account')
    region = db.Column(db.String(50), nullable=False, default='us-east-1')
    encrypted_access_key = db.Column(db.Text, nullable=False)
    encrypted_secret_key = db.Column(db.Text, nullable=False)
    key_hint = db.Column(db.String(20), nullable=False)  # e.g., 'AKIA****1234'
    is_active = db.Column(db.Boolean, default=True)
    last_polled_at = db.Column(db.DateTime, nullable=True)
    last_poll_status = db.Column(db.String(50), nullable=True)  # 'SUCCESS', 'FAILED', 'DEMO'
    last_poll_error = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    snapshots = db.relationship('UsageSnapshot', backref='aws_account', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id,
            'account_name': self.account_name,
            'region': self.region,
            'key_hint': self.key_hint,
            'is_active': self.is_active,
            'last_polled_at': self.last_polled_at.isoformat() if self.last_polled_at else None,
            'last_poll_status': self.last_poll_status,
            'last_poll_error': self.last_poll_error,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class UsageSnapshot(db.Model):
    __tablename__ = 'usage_snapshots'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    aws_account_id = db.Column(db.Integer, db.ForeignKey('aws_accounts.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # EC2 Metrics
    ec2_running_count = db.Column(db.Integer, default=0)
    ec2_total_count = db.Column(db.Integer, default=0)
    ec2_details_json = db.Column(db.Text, default='[]')  # List of instance dicts
    
    # S3 Metrics
    s3_bucket_count = db.Column(db.Integer, default=0)
    s3_total_size_bytes = db.Column(db.BigInteger, default=0)
    s3_total_size_gb = db.Column(db.Float, default=0.0)
    
    # Lambda Metrics
    lambda_function_count = db.Column(db.Integer, default=0)
    lambda_invocations_estimate = db.Column(db.Integer, default=0)
    
    # Rule-based estimated costs
    estimated_cost_hourly = db.Column(db.Float, default=0.0)
    estimated_cost_monthly = db.Column(db.Float, default=0.0)
    
    is_demo_data = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        import json
        details = []
        try:
            if self.ec2_details_json:
                details = json.loads(self.ec2_details_json)
        except Exception:
            details = []

        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'ec2': {
                'running_count': self.ec2_running_count,
                'total_count': self.ec2_total_count,
                'instances': details
            },
            's3': {
                'bucket_count': self.s3_bucket_count,
                'total_size_bytes': self.s3_total_size_bytes,
                'total_size_gb': round(self.s3_total_size_gb, 4)
            },
            'lambda': {
                'function_count': self.lambda_function_count,
                'invocations_estimate': self.lambda_invocations_estimate
            },
            'cost_estimate': {
                'hourly': round(self.estimated_cost_hourly, 4),
                'monthly': round(self.estimated_cost_monthly, 2)
            },
            'is_demo_data': self.is_demo_data
        }


class Threshold(db.Model):
    __tablename__ = 'thresholds'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    metric_type = db.Column(db.String(50), nullable=False)  # 'cost_monthly', 'ec2_running_count', 's3_storage_gb', 'lambda_count'
    operator = db.Column(db.String(10), nullable=False, default='gt')  # 'gt' (greater than), 'gte' (greater than or equal)
    threshold_value = db.Column(db.Float, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    notification_email = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    alerts = db.relationship('AlertLog', backref='threshold', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id,
            'metric_type': self.metric_type,
            'operator': self.operator,
            'threshold_value': self.threshold_value,
            'is_active': self.is_active,
            'notification_email': self.notification_email,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class AlertLog(db.Model):
    __tablename__ = 'alerts_log'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    threshold_id = db.Column(db.Integer, db.ForeignKey('thresholds.id', ondelete='SET NULL'), nullable=True)
    metric_type = db.Column(db.String(50), nullable=False)
    observed_value = db.Column(db.Float, nullable=False)
    threshold_value = db.Column(db.Float, nullable=False)
    message = db.Column(db.Text, nullable=False)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default='sent')  # 'sent', 'failed', 'logged'

    def to_dict(self):
        return {
            'id': self.id,
            'threshold_id': self.threshold_id,
            'metric_type': self.metric_type,
            'observed_value': self.observed_value,
            'threshold_value': self.threshold_value,
            'message': self.message,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'status': self.status
        }
