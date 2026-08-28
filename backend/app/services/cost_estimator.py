from typing import List, Dict, Any
from app.config import Config

def calculate_ec2_cost(instances: List[Dict[str, Any]]) -> Dict[str, float]:
    """
    Calculate hourly and estimated monthly EC2 cost based on running instance types.
    """
    rates = Config.EC2_HOURLY_RATES
    default_rate = rates.get('default', 0.0350)
    hourly_total = 0.0

    for inst in instances:
        # Only count running instances towards current hourly burn rate
        if inst.get('state') == 'running':
            itype = inst.get('instance_type', 'default')
            rate = rates.get(itype, default_rate)
            hourly_total += rate

    monthly_total = hourly_total * 730.0  # 730 avg hours per month
    return {
        'hourly': round(hourly_total, 4),
        'monthly': round(monthly_total, 2)
    }

def calculate_s3_cost(storage_gb: float) -> Dict[str, float]:
    """
    Calculate monthly and hourly S3 cost estimate using standard storage rates ($0.023/GB-mo).
    """
    rate_per_gb_month = Config.S3_RATE_PER_GB_MONTH
    monthly_total = storage_gb * rate_per_gb_month
    hourly_total = monthly_total / 730.0 if monthly_total > 0 else 0.0

    return {
        'hourly': round(hourly_total, 6),
        'monthly': round(monthly_total, 4)
    }

def calculate_lambda_cost(invocations_estimate: int) -> Dict[str, float]:
    """
    Calculate estimated Lambda invocation cost.
    Free tier grants 1M requests, but we estimate on-demand standard rates: $0.20 per 1M.
    """
    rate_per_million = Config.LAMBDA_RATE_PER_MILLION_INVOCATIONS
    monthly_total = (invocations_estimate / 1_000_000.0) * rate_per_million
    hourly_total = monthly_total / 730.0 if monthly_total > 0 else 0.0

    return {
        'hourly': round(hourly_total, 6),
        'monthly': round(monthly_total, 4)
    }

def estimate_total_cost(instances: List[Dict[str, Any]], storage_gb: float, lambda_invocations: int) -> Dict[str, float]:
    """
    Aggregates EC2, S3, and Lambda into overall estimated hourly and monthly cost.
    """
    ec2_c = calculate_ec2_cost(instances)
    s3_c = calculate_s3_cost(storage_gb)
    lam_c = calculate_lambda_cost(lambda_invocations)

    total_hourly = ec2_c['hourly'] + s3_c['hourly'] + lam_c['hourly']
    total_monthly = ec2_c['monthly'] + s3_c['monthly'] + lam_c['monthly']

    return {
        'hourly': round(total_hourly, 4),
        'monthly': round(total_monthly, 2),
        'breakdown': {
            'ec2': ec2_c,
            's3': s3_c,
            'lambda': lam_c
        }
    }
