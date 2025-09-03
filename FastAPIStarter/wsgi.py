#!/usr/bin/env python3
"""
WSGI entry point for Kafal Cooperative Society Flask application
This file is used for production deployment (Gunicorn, etc.)
"""

from app import app, db
from models import User, UserRole, MembershipStatus

def create_app():
    """Application factory pattern for deployment"""
    
    # Initialize database and create admin user if needed
    with app.app_context():
        try:
            # Import models to ensure tables are created
            import models
            db.create_all()
            
            # Create super admin if not exists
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
                print('✅ Super admin created: president@gmail.com / president123')
                
        except Exception as e:
            print(f'⚠️ Database initialization error: {e}')
            db.session.rollback()
    
    return app

# For WSGI servers
app = create_app()
application = app

if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
