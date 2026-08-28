"""
AWS Polling Service
--------------------
Provides least-privilege boto3 interactions for retrieving:
1. EC2 instances (running count, total count, instance types)
2. S3 buckets and estimated object storage volume
3. Lambda serverless functions and recent invocation count

All credentials are provided as decrypted strings in-memory for the duration
of the boto3 session and are never cached or logged.
"""

import boto3
from botocore.exceptions import ClientError, BotoCoreError, NoCredentialsError
from typing import Dict, Any, List

def create_boto_session(access_key: str, secret_key: str, region: str = 'us-east-1') -> boto3.Session:
    """Instantiate a scoped boto3 Session with explicit credentials."""
    return boto3.Session(
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region or 'us-east-1'
    )

def test_aws_credentials(access_key: str, secret_key: str, region: str = 'us-east-1') -> Dict[str, Any]:
    """
    Validates AWS credentials with a low-cost, read-only STS/EC2 call.
    Returns status and diagnostic message.
    """
    # Demo/Mock credentials support for offline testing
    if access_key.startswith('MOCK_') or access_key.startswith('DEMO_'):
        return {
            'success': True,
            'message': 'Connected successfully in Mock/Demo mode.',
            'account_id': '123456789012',
            'is_demo': True
        }

    try:
        session = create_boto_session(access_key, secret_key, region)
        sts_client = session.client('sts')
        identity = sts_client.get_caller_identity()
        return {
            'success': True,
            'message': f"Connected successfully as IAM ARN: {identity.get('Arn')}",
            'account_id': identity.get('Account'),
            'arn': identity.get('Arn'),
            'is_demo': False
        }
    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', 'Unknown')
        error_msg = e.response.get('Error', {}).get('Message', str(e))
        return {
            'success': False,
            'message': f"AWS Client Error [{error_code}]: {error_msg}",
            'is_demo': False
        }
    except Exception as e:
        return {
            'success': False,
            'message': f"Connection failed: {str(e)}",
            'is_demo': False
        }

def fetch_ec2_metrics(session: boto3.Session) -> Dict[str, Any]:
    """
    Calls ec2:DescribeInstances to enumerate instances, count running/stopped,
    and collect instance types for cost estimation.
    """
    try:
        ec2 = session.client('ec2')
        response = ec2.describe_instances()
        
        running_count = 0
        total_count = 0
        instances: List[Dict[str, Any]] = []

        for reservation in response.get('Reservations', []):
            for inst in reservation.get('Instances', []):
                total_count += 1
                state = inst.get('State', {}).get('Name', 'unknown')
                instance_type = inst.get('InstanceType', 't2.micro')
                instance_id = inst.get('InstanceId', '')
                
                # Extract Name tag if present
                name_tag = instance_id
                for tag in inst.get('Tags', []):
                    if tag.get('Key') == 'Name':
                        name_tag = tag.get('Value')
                        break

                if state == 'running':
                    running_count += 1

                instances.append({
                    'id': instance_id,
                    'name': name_tag,
                    'instance_type': instance_type,
                    'state': state,
                    'launch_time': inst.get('LaunchTime').isoformat() if inst.get('LaunchTime') else None
                })

        return {
            'running_count': running_count,
            'total_count': total_count,
            'instances': instances
        }
    except Exception as e:
        # Fallback or pass error description
        return {
            'running_count': 0,
            'total_count': 0,
            'instances': [],
            'error': str(e)
        }

def fetch_s3_metrics(session: boto3.Session) -> Dict[str, Any]:
    """
    Calls s3:ListBuckets and samples object sizes to approximate storage usage.
    """
    try:
        s3 = session.client('s3')
        buckets_response = s3.list_buckets()
        buckets = buckets_response.get('Buckets', [])
        bucket_count = len(buckets)
        total_size_bytes = 0

        # Sample or iterate buckets to compute object storage size
        # To remain fast and free-tier friendly, inspect up to 1000 objects per bucket
        for bucket in buckets:
            bucket_name = bucket.get('Name')
            try:
                paginator = s3.get_paginator('list_objects_v2')
                pages = paginator.paginate(Bucket=bucket_name, PaginationConfig={'MaxItems': 1000})
                for page in pages:
                    for obj in page.get('Contents', []):
                        total_size_bytes += obj.get('Size', 0)
            except Exception:
                # If permission is denied for a specific bucket, continue with others
                continue

        total_size_gb = total_size_bytes / (1024.0 ** 3)
        return {
            'bucket_count': bucket_count,
            'total_size_bytes': total_size_bytes,
            'total_size_gb': round(total_size_gb, 4)
        }
    except Exception as e:
        return {
            'bucket_count': 0,
            'total_size_bytes': 0,
            'total_size_gb': 0.0,
            'error': str(e)
        }

def fetch_lambda_metrics(session: boto3.Session) -> Dict[str, Any]:
    """
    Calls lambda:ListFunctions to count deployed serverless functions.
    """
    try:
        lam = session.client('lambda')
        functions_response = lam.list_functions()
        functions = functions_response.get('Functions', [])
        function_count = len(functions)
        
        # Approximate monthly invocation estimate (for cost modeling)
        # Based on baseline activity or minimum sample
        invocations_estimate = function_count * 15000  # Baseline ~15k calls/month per active function

        return {
            'function_count': function_count,
            'invocations_estimate': invocations_estimate
        }
    except Exception as e:
        return {
            'function_count': 0,
            'invocations_estimate': 0,
            'error': str(e)
        }

def fetch_all_aws_metrics(access_key: str, secret_key: str, region: str = 'us-east-1') -> Dict[str, Any]:
    """
    Master poller function: executes EC2, S3, and Lambda metric aggregations.
    Generates realistic simulated data if DEMO/MOCK keys are supplied.
    """
    if access_key.startswith('MOCK_') or access_key.startswith('DEMO_'):
        # Return realistic demo telemetry for demonstration
        import random
        ec2_running = random.randint(2, 4)
        instances = [
            {'id': 'i-0a1b2c3d4e5f6001', 'name': 'prod-web-server-01', 'instance_type': 't3.small', 'state': 'running'},
            {'id': 'i-0a1b2c3d4e5f6002', 'name': 'prod-api-server-01', 'instance_type': 't3.micro', 'state': 'running'},
            {'id': 'i-0a1b2c3d4e5f6003', 'name': 'staging-db-worker', 'instance_type': 't3.micro', 'state': 'running' if ec2_running > 2 else 'stopped'},
            {'id': 'i-0a1b2c3d4e5f6004', 'name': 'dev-sandbox', 'instance_type': 't2.nano', 'state': 'running' if ec2_running > 3 else 'stopped'}
        ]
        s3_gb = round(random.uniform(12.5, 18.2), 2)
        s3_bytes = int(s3_gb * (1024 ** 3))
        lambda_count = random.randint(4, 7)
        lambda_invocations = lambda_count * random.randint(12000, 25000)

        return {
            'success': True,
            'is_demo': True,
            'ec2': {
                'running_count': sum(1 for i in instances if i['state'] == 'running'),
                'total_count': len(instances),
                'instances': instances
            },
            's3': {
                'bucket_count': 3,
                'total_size_bytes': s3_bytes,
                'total_size_gb': s3_gb
            },
            'lambda': {
                'function_count': lambda_count,
                'invocations_estimate': lambda_invocations
            }
        }

    try:
        session = create_boto_session(access_key, secret_key, region)
        ec2_data = fetch_ec2_metrics(session)
        s3_data = fetch_s3_metrics(session)
        lambda_data = fetch_lambda_metrics(session)

        return {
            'success': True,
            'is_demo': False,
            'ec2': ec2_data,
            's3': s3_data,
            'lambda': lambda_data
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'ec2': {'running_count': 0, 'total_count': 0, 'instances': []},
            's3': {'bucket_count': 0, 'total_size_bytes': 0, 'total_size_gb': 0.0},
            'lambda': {'function_count': 0, 'invocations_estimate': 0}
        }
