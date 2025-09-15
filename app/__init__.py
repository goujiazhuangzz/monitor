from flask import Flask
from flask_sock import Sock
import os
import logging
from werkzeug.serving import is_running_from_reloader

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_app():
    # Get the directory of this script
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    TEMPLATE_DIR = os.path.join(BASE_DIR, 'app', 'templates')
    STATIC_DIR = os.path.join(BASE_DIR, 'app', 'static')
    
    app = Flask(__name__, 
                template_folder=TEMPLATE_DIR,
                static_folder=STATIC_DIR,
                static_url_path='/static')
    sock = Sock(app)
    
    # Generate a random secret key for sessions
    app.secret_key = os.urandom(24)
    
    # 禁用 Flask 的开发服务器警告
    import sys
    cli = sys.modules.get('flask.cli')
    if cli:
        cli.show_server_banner = lambda *x: None

    # Store paths in app config
    app.config['BASE_DIR'] = BASE_DIR
    app.config['TEMPLATE_DIR'] = TEMPLATE_DIR
    app.config['STATIC_DIR'] = STATIC_DIR
    app.config['LOGS_DIR'] = os.path.join(BASE_DIR, 'script_logs')
    app.config['SSH_CONFIG_FILE'] = os.path.join(BASE_DIR, 'ssh_config.json')
    app.config['MONITOR_CONFIG_FILE'] = os.path.join(BASE_DIR, 'monitor_config.json')

    # Ensure templates and logs directories exist
    if not os.path.exists(TEMPLATE_DIR):
        os.makedirs(TEMPLATE_DIR)
        
    if not os.path.exists(app.config['LOGS_DIR']):
        os.makedirs(app.config['LOGS_DIR'])

    # Create default SSH config file if it doesn't exist
    if not os.path.exists(app.config['SSH_CONFIG_FILE']):
        default_config = {
            "connections": []
        }
        with open(app.config['SSH_CONFIG_FILE'], 'w') as f:
            import json
            json.dump(default_config, f, indent=2)

    # Create default monitor config file if it doesn't exist
    if not os.path.exists(app.config['MONITOR_CONFIG_FILE']):
        default_config = {
            "monitor_paths": ["."],
            "exclude_patterns": ["monitor.py"]
        }
        with open(app.config['MONITOR_CONFIG_FILE'], 'w') as f:
            import json
            json.dump(default_config, f, indent=2)
    
    # Initialize authentication
    from app.utils.auth import AuthManager
    app.auth_manager = AuthManager(app)
    
    # Import and register blueprints
    from app.api.process_api import process_bp
    from app.api.script_api import script_bp
    from app.api.ssh_api import ssh_bp
    from app.api.system_api import system_bp
    from app.api.config_api import config_bp
    from app.api.auth_api import auth_bp
    
    app.register_blueprint(process_bp)
    app.register_blueprint(script_bp)
    app.register_blueprint(ssh_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(config_bp)
    app.register_blueprint(auth_bp)
    
    # Import and initialize WebSocket routes
    from app.api.ssh_websocket import init_ssh_websocket_routes
    init_ssh_websocket_routes(sock)
    
    # Authentication decorator
    def require_auth(f):
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from flask import session, redirect, url_for
            if 'username' not in session:
                return redirect(url_for('auth.login'))
            return f(*args, **kwargs)
        return decorated_function
    
    # Apply authentication to index route
    @app.route('/')
    @require_auth
    def index():
        from flask import render_template
        return render_template('index.html')
    
    # Explicitly handle favicon.ico
    @app.route('/favicon.ico')
    def favicon():
        from flask import send_from_directory
        return send_from_directory(os.path.join(app.root_path, 'static'),
                                   'favicon.ico', mimetype='image/vnd.microsoft.icon')
    
    # Add app reference to request context
    @app.before_request
    def before_request():
        from flask import request
        request.app = app
    
    return app, sock