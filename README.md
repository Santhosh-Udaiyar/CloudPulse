# CloudPulse ☁️📊

> **Cloud Resource Usage & Cost Monitoring Dashboard**  
> A college mini-project demonstrating secure cloud observability, least-privilege IAM polling, rule-based cost modeling, snapshot tracking, and automated threshold alerts.

---

## 📌 Architecture Overview

```mermaid
flowchart TD
    subgraph Frontend ["Frontend (HTML5 / Vanilla JS / Chart.js)"]
        UI["Dashboard & Settings UI"]
        AuthJS["JWT Session Manager"]
        ChartJS["Chart.js Telemetry Views"]
    end

    subgraph Backend ["Backend (Flask REST API)"]
        Routes["REST Endpoints (/api/*)"]
        JWTAuth["JWT Authentication & Werkzeug Hashing"]
        Scheduler["APScheduler Background Worker"]
        Crypto["Fernet AES Encryption (At-Rest)"]
        AWSClient["Boto3 Read-Only Client"]
        CostCalc["Rule-Based Cost Estimator"]
        AlertEngine["Threshold Evaluator"]
        MailService["Flask-Mail Alert Dispatcher"]
    end

    subgraph Storage ["Database (MySQL / SQLAlchemy)"]
        DB[(Users, Accounts, Snapshots, Thresholds, AlertLogs)]
    end

    subgraph Cloud ["AWS Cloud (Read-Only)"]
        EC2["EC2 Instances"]
        S3["S3 Buckets & Storage"]
        Lambda["Lambda Serverless"]
    end

    UI -->|Bearer JWT HTTP Requests| Routes
    Routes --> JWTAuth
    Routes --> Crypto
    Scheduler --> AWSClient
    Routes -->|Manual 'Refresh Now'| AWSClient
    AWSClient -->|boto3 API Calls| EC2
    AWSClient -->|boto3 API Calls| S3
    AWSClient -->|boto3 API Calls| Lambda
    AWSClient --> CostCalc
    CostCalc --> DB
    CostCalc --> AlertEngine
    AlertEngine -->|Threshold Breached| MailService
    AlertEngine --> DB
    Routes -->|Telemetry & Time-Series| ChartJS
```

---

## ✨ Features

1. **Authentication & Session Security**:
   - User registration and login with secure password hashing (`werkzeug.security.generate_password_hash`).
   - Stateless JWT tokens (`PyJWT`) with automatic expiration and header verification.
2. **Secure AWS Integration**:
   - Connects least-privilege read-only AWS IAM credentials.
   - Credentials are encrypted at rest using `cryptography.fernet` (AES-128) and decrypted strictly in-memory during active polling calls.
   - AWS Secret Keys are never exposed or logged; Access Keys are masked (`AKIA****1234`).
   - Built-in **Sandbox Demo Mode** for testing without live AWS billing.
3. **Automated & On-Demand Usage Polling**:
   - `boto3` queries EC2 running/stopped instances, S3 total bucket storage, and Lambda serverless counts.
   - Background periodic polling via `APScheduler`.
   - On-demand instant polling via the dashboard **"Refresh Now"** button.
4. **Rule-Based Cost Estimation**:
   - Computes realistic hourly and monthly cost projections based on active instance types, storage GB-months, and Lambda execution estimates.
5. **Interactive Telemetry Visualizations**:
   - Powered by **Chart.js** with dark-mode observability styling.
   - Historical time-series trends (EC2 instances, S3 GBs, Lambda counts) with 24h, 7d, and 30d views.
   - Monthly cost projection trend line and resource cost breakdown doughnut chart.
6. **Threshold Rules & Email Alerts**:
   - User-defined thresholds for monthly budget, hourly burn rate, running EC2 counts, or S3 storage limits.
   - Automatic `AlertLog` audit records and alert dispatch via `Flask-Mail`.

---

## 🛡️ AWS Least-Privilege IAM Policy

To connect a live AWS account safely, create an IAM User with **only** the following read-only policy attached:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CloudPulseReadOnlyEC2",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeInstanceStatus",
        "ec2:DescribeRegions"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudPulseReadOnlyS3",
      "Effect": "Allow",
      "Action": [
        "s3:ListAllMyBuckets",
        "s3:ListBucket",
        "s3:GetBucketLocation"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudPulseReadOnlyLambda",
      "Effect": "Allow",
      "Action": [
        "lambda:ListFunctions",
        "lambda:GetFunction"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudPulseSTSIdentity",
      "Effect": "Allow",
      "Action": [
        "sts:GetCallerIdentity"
      ],
      "Resource": "*"
    }
  ]
}
```

> [!NOTE]
> CloudPulse does **not** require nor request write, terminate, create, or administrator permissions.

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- **Python 3.9+** installed
- **MySQL** (optional — SQLite works out-of-the-box by default for instant local execution)

---

### 2. Backend Setup

1. Open your terminal and navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Create and activate a Python virtual environment:
   ```bash
   # Windows PowerShell
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Install required packages:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables:
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

   **Environment Variables Reference (`.env`):**
   | Variable | Description | Default / Example |
   |---|---|---|
   | `SECRET_KEY` | Flask session secret | `dev-secret-key` |
   | `JWT_SECRET_KEY` | Secret key for signing JWT tokens | `jwt-secret-key` |
   | `FERNET_KEY` | Base64 32-byte key for encrypting AWS secrets | Generate via Python Fernet or auto-generated |
   | `DATABASE_URI` | Database connection URI | `sqlite:///cloudpulse.db` or `mysql+pymysql://root:password@localhost:3306/cloudpulse` |
   | `POLL_INTERVAL_MINUTES` | Frequency of background polling | `5` |
   | `MAIL_SUPPRESS_SEND` | Suppress SMTP network dispatch (logs to console) | `False` |

5. Run the application:
   ```bash
   python run.py
   ```

The application will start on **`http://127.0.0.1:5000`**.

---

### 3. Using the Web Dashboard

1. Open **`http://localhost:5000`** in your browser.
2. Click **"Create Free Account"** (e.g. `admin` / `password123`).
3. After logging in, you will be redirected to the **Dashboard**.
4. Go to **AWS & Alerts Settings**:
   - **Live AWS**: Paste your read-only IAM Access Key & Secret Key, select region, and click **Connect & Save Credentials**.
   - **Zero-Cost Demo Mode**: Click **🪄 Fill Demo Sandbox Keys** and then **Connect & Save Credentials** to simulate live telemetry instantly without incurring AWS usage.
5. Head back to the **Dashboard** and click **"Refresh Now"** to view real-time resource graphs, EC2 instances, S3 storage volumes, and cost estimates.
6. Set an alert rule under **Settings** (e.g., alert if monthly cost exceeds `$10`) and observe triggered alerts in the dashboard.

---

## 🗄️ Database Schema

The database schema is managed via SQLAlchemy ORM and includes 5 core tables:

1. **`users`**: User credentials, email, and password hashes.
2. **`aws_accounts`**: Encrypted AWS access & secret keys, region, status, and last polled timestamp.
3. **`usage_snapshots`**: Time-series log containing EC2 running counts, S3 storage bytes/GB, Lambda function numbers, and estimated hourly/monthly costs.
4. **`thresholds`**: Configured alert conditions (metric type, operator, target limit, recipient email).
5. **`alerts_log`**: Historical audit log of every triggered breach event with observed value and delivery status.

---

## 🔮 Future Scope (Out of Scope for Mini Project)

- Multi-cloud monitoring (GCP Cloud Monitoring & Azure Resource Graph).
- Multi-account AWS Organizations cross-account role assumption (STS AssumeRole).
- Real-time Webhook notifications (Slack / Discord / Microsoft Teams).
- Automated remediation playbooks (e.g. auto-stop untagged non-production EC2 instances).
- Native AWS Cost Explorer and AWS Budgets billing API ingestion.

---

## 📄 License
MIT License — Built for academic and demonstration purposes.
