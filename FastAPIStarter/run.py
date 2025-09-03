#!/usr/bin/env python3
"""
Simple Flask app runner for the Kafal Cooperative Society website
"""

import os
from app import app, db

def initialize_database():
    """Initialize database and create admin user"""
    with app.app_context():
        try:
            # Import models to ensure tables are created
            import models
            db.create_all()
            print("Database tables created successfully!")
            
            # Create super admin if not exists
            from models import User, UserRole, MembershipStatus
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
            else:
                print('Super admin already exists')
                
        except Exception as e:
            print(f'Database initialization error: {e}')

def run_app():
    """Run the Flask application"""
    print("Starting Kafal Cooperative Society Website...")
    initialize_database()
    
    port = int(os.environ.get('PORT', 5000))
    print(f"Server starting on http://127.0.0.1:{port}")
    print("Also accessible on your local network")
    print("Admin login: president@gmail.com / president123")
    print("Press Ctrl+C to stop the server")
    print("-" * 50)
    
    app.run(host='0.0.0.0', port=port, debug=True)

if __name__ == '__main__':
    run_app()
