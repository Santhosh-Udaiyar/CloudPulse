"""
CloudPulse Automated Test Suite
Verifies Auth, Encryption, AWS Polling, Cost Estimator, Thresholds, and Alerts
"""

import unittest
import json
import os
from app import create_app
from app.models import db, User, AwsAccount, UsageSnapshot, Threshold, AlertLog
from app.services.crypto_utils import encrypt_value, decrypt_value, mask_access_key
from app.services.cost_estimator import estimate_total_cost

class CloudPulseTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing with in-memory SQLite DB
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_crypto_utils(self):
        """Test Fernet encryption, decryption, and key masking."""
        secret = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
        encrypted = encrypt_value(secret)
        self.assertNotEqual(secret, encrypted)
        decrypted = decrypt_value(encrypted)
        self.assertEqual(secret, decrypted)

        masked = mask_access_key("AKIAIOSFODNN7EXAMPLE")
        self.assertEqual(masked, "AKIA****MPLE")

    def test_cost_estimator(self):
        """Test rule-based cost calculations for EC2, S3, and Lambda."""
        instances = [
            {'instance_type': 't3.micro', 'state': 'running'},
            {'instance_type': 't3.small', 'state': 'running'},
            {'instance_type': 't2.micro', 'state': 'stopped'}
        ]
        storage_gb = 100.0
        lambda_invocations = 2_000_000

        cost = estimate_total_cost(instances, storage_gb, lambda_invocations)
        self.assertGreater(cost['hourly'], 0)
        self.assertGreater(cost['monthly'], 0)
        self.assertIn('breakdown', cost)
        # S3 for 100 GB @ 0.023 = 2.30
        self.assertAlmostEqual(cost['breakdown']['s3']['monthly'], 2.30, places=2)
        # Lambda for 2M invocations @ 0.20/M = 0.40
        self.assertAlmostEqual(cost['breakdown']['lambda']['monthly'], 0.40, places=2)

    def test_auth_workflow(self):
        """Test user registration, login, and JWT protected endpoint."""
        # 1. Register
        res = self.client.post('/api/auth/register', json={
            'username': 'testuser',
            'email': 'test@cloudpulse.local',
            'password': 'password123'
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        token = data.get('token')
        self.assertTrue(token)

        # 2. Login
        res_login = self.client.post('/api/auth/login', json={
            'username': 'testuser',
            'password': 'password123'
        })
        self.assertEqual(res_login.status_code, 200)
        token_login = res_login.get_json().get('token')

        # 3. Get /me
        res_me = self.client.get('/api/auth/me', headers={'Authorization': f'Bearer {token_login}'})
        self.assertEqual(res_me.status_code, 200)
        self.assertEqual(res_me.get_json()['user']['username'], 'testuser')

    def test_aws_account_and_polling_flow(self):
        """Test connecting demo AWS account, polling usage, snapshot creation, and alerts."""
        # Register user
        reg_res = self.client.post('/api/auth/register', json={
            'username': 'cloudadmin',
            'email': 'admin@cloudpulse.local',
            'password': 'adminpassword'
        })
        token = reg_res.get_json()['token']
        headers = {'Authorization': f'Bearer {token}'}

        # Save Demo AWS Credentials
        acc_res = self.client.post('/api/aws-account', headers=headers, json={
            'account_name': 'Demo AWS Project',
            'region': 'us-east-1',
            'access_key': 'DEMO_AKIAEXAMPLE12345',
            'secret_key': 'DEMO_SECRETKEY1234567890'
        })
        self.assertEqual(acc_res.status_code, 200)
        self.assertEqual(acc_res.get_json()['account']['key_hint'], 'DEMO****2345')

        # Create a threshold rule (Cost > $1.00)
        th_res = self.client.post('/api/thresholds', headers=headers, json={
            'metric_type': 'cost_monthly',
            'operator': 'gt',
            'threshold_value': 1.0,
            'notification_email': 'admin@cloudpulse.local'
        })
        self.assertEqual(th_res.status_code, 201)

        # Trigger Manual Refresh
        poll_res = self.client.post('/api/usage/refresh', headers=headers)
        self.assertEqual(poll_res.status_code, 200)
        poll_data = poll_res.get_json()
        self.assertIn('snapshot', poll_data)
        self.assertGreater(poll_data['snapshot']['ec2']['running_count'], 0)

        # Verify Summary endpoint
        summary_res = self.client.get('/api/usage/summary', headers=headers)
        self.assertEqual(summary_res.status_code, 200)
        self.assertTrue(summary_res.get_json()['connected'])

        # Verify Snapshots endpoint
        snaps_res = self.client.get('/api/usage/snapshots?range=7d', headers=headers)
        self.assertEqual(snaps_res.status_code, 200)
        self.assertGreater(len(snaps_res.get_json()['snapshots']), 0)

        # Verify Alerts endpoint
        alerts_res = self.client.get('/api/alerts', headers=headers)
        self.assertEqual(alerts_res.status_code, 200)
        self.assertGreater(len(alerts_res.get_json()['alerts']), 0)

if __name__ == '__main__':
    unittest.main()
