import os
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
from app.config import Config
from app.models import db
from app.services.mail_service import mail
from app.services.poller import poll_all_active_accounts

scheduler = BackgroundScheduler(daemon=True)

def create_app(config_class=Config):
    # Frontend directory path
    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(__file__)), '..', 'frontend'))
    
    app = Flask(__name__, static_folder=frontend_dir, static_url_path='')
    app.config.from_object(config_class)

    # Enable CORS for all routes
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Initialize extensions
    db.init_app(app)
    mail.init_app(app)

    # Register API Blueprints
    from app.routes.auth import auth_bp
    from app.routes.aws_account import aws_bp
    from app.routes.usage import usage_bp
    from app.routes.thresholds import thresholds_bp
    from app.routes.alerts import alerts_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(aws_bp)
    app.register_blueprint(usage_bp)
    app.register_blueprint(thresholds_bp)
    app.register_blueprint(alerts_bp)

    # Healthcheck route
    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'service': 'CloudPulse Monitoring API',
            'version': '1.0.0'
        }), 200

    # Serve Frontend UI directly through Flask
    @app.route('/')
    def serve_index():
        return send_from_directory(frontend_dir, 'index.html')

    @app.route('/<path:path>')
    def serve_static(path):
        if os.path.exists(os.path.join(frontend_dir, path)):
            return send_from_directory(frontend_dir, path)
        return send_from_directory(frontend_dir, 'index.html')

    # Create tables automatically
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            app.logger.error(f"Error creating database tables: {e}")

    # Initialize Background Polling Scheduler
    # Avoid duplicate scheduler startup when Flask reloader is active
    if not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        poll_interval = app.config.get('POLL_INTERVAL_MINUTES', 5)
        scheduler.add_job(
            func=poll_all_active_accounts,
            trigger="interval",
            minutes=poll_interval,
            args=[app],
            id='aws_usage_poller_job',
            replace_existing=True
        )
        if not scheduler.running:
            try:
                scheduler.start()
                app.logger.info(f"APScheduler started: Polling every {poll_interval} minutes.")
            except Exception as e:
                app.logger.warning(f"Could not start scheduler: {e}")

    return app
