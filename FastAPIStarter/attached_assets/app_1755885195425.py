import os
import logging
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "kafal_cooperative_secret_key_2024")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///kafal_cooperative.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'member_login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

with app.app_context():
    # Import models to ensure tables are created
    import models
    db.create_all()
    
    # Create super admin if not exists
    from models import User, UserRole, MembershipStatus
    try:
        super_admin = User.query.filter_by(email='president@gmail.com').first()
        if not super_admin:
            super_admin = User(
                email='president@gmail.com',
                first_name='President',
                last_name='Admin',
                phone='0000000000',
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                membership_status=MembershipStatus.ACTIVE
            )
            super_admin.set_password('president123')
            db.session.add(super_admin)
            db.session.commit()
            print('Super admin created: president@gmail.com / president123')
    except Exception as e:
        print(f'Super admin creation skipped: {e}')

# Import routes after app creation
import routes
