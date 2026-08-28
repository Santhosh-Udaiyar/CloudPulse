import os
import base64
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

class Config:
    """Base application configuration."""
    SECRET_KEY = os.getenv('SECRET_KEY', 'cloudpulse-default-dev-secret-key')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'cloudpulse-jwt-dev-secret-key')
    JWT_ACCESS_TOKEN_EXPIRES_HOURS = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES_HOURS', '24'))
    
    # Fernet encryption key for AWS credentials at rest (32 url-safe base64-encoded bytes)
    FERNET_KEY = os.getenv('FERNET_KEY')
    if not FERNET_KEY:
        # Fallback generated key for local dev if not specified
        FERNET_KEY = Fernet.generate_key().decode('utf-8')
    elif isinstance(FERNET_KEY, str):
        # Validate or pad if necessary
        try:
            Fernet(FERNET_KEY.encode('utf-8'))
        except Exception:
            # Fallback if invalid string
            FERNET_KEY = Fernet.generate_key().decode('utf-8')

    # Database Configuration (MySQL default or SQLite fallback)
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URI', 'sqlite:///cloudpulse.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # APScheduler Polling Interval (in minutes)
    POLL_INTERVAL_MINUTES = int(os.getenv('POLL_INTERVAL_MINUTES', '5'))
    
    # Mail settings
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'localhost')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '25'))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'False').lower() in ('true', '1', 't')
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', None)
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD', None)
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'alerts@cloudpulse.local')
    MAIL_SUPPRESS_SEND = os.getenv('MAIL_SUPPRESS_SEND', 'False').lower() in ('true', '1', 't')

    # Rule-based estimated AWS unit pricing (USD)
    # Clearly labeled in UI as estimates based on typical us-east-1 on-demand rates
    EC2_HOURLY_RATES = {
        't2.nano': 0.0058,
        't2.micro': 0.0116,
        't2.small': 0.023,
        't2.medium': 0.0464,
        't2.large': 0.0928,
        't3.nano': 0.0052,
        't3.micro': 0.0104,
        't3.small': 0.0208,
        't3.medium': 0.0416,
        't3.large': 0.0832,
        't3.xlarge': 0.1664,
        't4g.micro': 0.0084,
        't4g.small': 0.0168,
        'm5.large': 0.096,
        'c5.large': 0.085,
        'default': 0.0350  # Average estimate if instance type is unrecognized
    }
    
    # S3 standard storage cost: ~$0.023 per GB-month (~730 hours in a month)
    S3_RATE_PER_GB_MONTH = 0.023
    
    # Lambda cost: $0.20 per 1M requests (~$0.0000002 per request)
    LAMBDA_RATE_PER_MILLION_INVOCATIONS = 0.20
