import os
from app import create_app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"==================================================")
    print(f">> CloudPulse Server Starting on http://127.0.0.1:{port}")
    print(f">> Dashboard UI: http://127.0.0.1:{port}/dashboard.html")
    print(f">> Auth & API:   http://127.0.0.1:{port}/api/health")
    print(f"==================================================")
    app.run(host='0.0.0.0', port=port, debug=True)
