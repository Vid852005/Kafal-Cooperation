#!/usr/bin/env python3
"""
Demo data creation script for Kafal Cooperative Society
This script creates demo users, transactions, loans, and service applications
"""

import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal
import random

# Add the current directory to path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import (
    User, UserRole, MembershipStatus, 
    Loan, LoanStatus,
    Transaction, TransactionType,
    Notice,
    ServiceApplication, ServiceType, ServiceApplicationStatus,
    Payment, PaymentStatus,
    PaymentLog
)

def create_demo_data():
    """Create comprehensive demo data for the application"""
    
    with app.app_context():
        print("🚀 Creating demo data for Kafal Cooperative Society...")
        
        # Create tables if they don't exist
        db.create_all()
        
        # Demo members data
        demo_members = [
            {
                'email': 'demo.member@gmail.com',
                'password': 'member123',
                'first_name': 'Demo',
                'last_name': 'Member',
                'phone': '9876543210',
                'address': '123 Demo Street, Cooperative Nagar',
                'city': 'Kathmandu',
                'state': 'Bagmati',
                'pincode': '44600',
                'aadhaar_number': '123456789012',
                'pan_number': 'ABCDE1234F',
                'occupation': 'Software Engineer',
                'monthly_income': 85000.0,
                'employer_name': 'Tech Solutions Pvt Ltd',
                'role': UserRole.MEMBER,
                'membership_status': MembershipStatus.ACTIVE,
                'membership_fee': 500.0
            },
            {
                'email': 'active.member@gmail.com', 
                'password': 'active123',
                'first_name': 'Active',
                'last_name': 'Saver',
                'phone': '9876543211',
                'address': '456 Savings Lane, Financial District',
                'city': 'Lalitpur',
                'state': 'Bagmati',
                'pincode': '44700',
                'aadhaar_number': '123456789013',
                'pan_number': 'BCDEF2345G',
                'occupation': 'Teacher',
                'monthly_income': 45000.0,
                'employer_name': 'Public School',
                'role': UserRole.MEMBER,
                'membership_status': MembershipStatus.ACTIVE,
                'membership_fee': 500.0
            },
            {
                'email': 'business.owner@gmail.com',
                'password': 'business123', 
                'first_name': 'Business',
                'last_name': 'Owner',
                'phone': '9876543212',
                'address': '789 Enterprise Road, Business Park',
                'city': 'Bhaktapur',
                'state': 'Bagmati', 
                'pincode': '44800',
                'aadhaar_number': '123456789014',
                'pan_number': 'CDEFG3456H',
                'occupation': 'Business Owner',
                'monthly_income': 150000.0,
                'employer_name': 'Self Employed',
                'role': UserRole.MEMBER,
                'membership_status': MembershipStatus.ACTIVE,
                'membership_fee': 500.0
            },
            {
                'email': 'demo.admin@gmail.com',
                'password': 'admin123',
                'first_name': 'Demo',
                'last_name': 'Admin',
                'phone': '9876543213',
                'address': '100 Admin Street, Management Block',
                'city': 'Kathmandu',
                'state': 'Bagmati',
                'pincode': '44600',
                'aadhaar_number': '123456789015',
                'pan_number': 'DEFGH4567I',
                'occupation': 'Administrator',
                'monthly_income': 65000.0,
                'employer_name': 'Kafal Cooperative',
                'role': UserRole.ADMIN,
                'membership_status': MembershipStatus.ACTIVE,
                'membership_fee': 500.0
            }
        ]
        
        created_users = []
        
        # Create demo users
        for member_data in demo_members:
            # Check if user already exists
            existing_user = User.query.filter_by(email=member_data['email']).first()
            if existing_user:
                print(f"   ⚠️  User {member_data['email']} already exists, skipping...")
                created_users.append(existing_user)
                continue
                
            user = User(
                email=member_data['email'],
                first_name=member_data['first_name'],
                last_name=member_data['last_name'],
                phone=member_data['phone'],
                address=member_data['address'],
                city=member_data['city'],
                state=member_data['state'],
                pincode=member_data['pincode'],
                aadhaar_number=member_data['aadhaar_number'],
                pan_number=member_data['pan_number'],
                occupation=member_data['occupation'],
                monthly_income=member_data['monthly_income'],
                employer_name=member_data['employer_name'],
                role=member_data['role'],
                membership_status=member_data['membership_status'],
                membership_fee=member_data['membership_fee'],
                is_active=True,
                created_at=datetime.utcnow() - timedelta(days=random.randint(30, 365))
            )
            user.set_password(member_data['password'])
            db.session.add(user)
            created_users.append(user)
            print(f"   ✅ Created user: {member_data['email']} / {member_data['password']}")
            
        db.session.commit()
        
        # Create demo transactions for active members
        print("\n💰 Creating demo transactions...")
        transaction_types = [
            (TransactionType.DEPOSIT, "Monthly Savings Deposit"),
            (TransactionType.DEPOSIT, "Fixed Deposit Investment"), 
            (TransactionType.DEPOSIT, "Emergency Fund Contribution"),
            (TransactionType.WITHDRAWAL, "Emergency Withdrawal"),
            (TransactionType.MEMBERSHIP_FEE, "Membership Fee Payment"),
            (TransactionType.STOCK_PURCHASE, "Cooperative Share Purchase"),
        ]
        
        for user in created_users[:3]:  # First 3 users (members only)
            # Create 5-10 random transactions per user
            num_transactions = random.randint(5, 10)
            for i in range(num_transactions):
                trans_type, desc = random.choice(transaction_types)
                
                if trans_type == TransactionType.WITHDRAWAL:
                    amount = random.uniform(1000, 15000)
                elif trans_type == TransactionType.MEMBERSHIP_FEE:
                    amount = 500.0
                elif trans_type == TransactionType.STOCK_PURCHASE:
                    amount = random.uniform(2000, 10000)
                else:
                    amount = random.uniform(2000, 25000)
                
                transaction = Transaction(
                    user_id=user.id,
                    transaction_type=trans_type,
                    amount=amount,
                    description=desc,
                    reference_number=f"TXN{random.randint(100000, 999999)}",
                    created_at=datetime.utcnow() - timedelta(days=random.randint(1, 90))
                )
                db.session.add(transaction)
                
        print("   ✅ Created demo transactions")
        
        # Create demo loans
        print("\n🏦 Creating demo loans...")
        loan_purposes = [
            "Home Renovation",
            "Small Business Expansion", 
            "Education Loan",
            "Medical Emergency",
            "Vehicle Purchase",
            "Wedding Expenses"
        ]
        
        for i, user in enumerate(created_users[:3]):
            # Create 1-2 loans per user
            num_loans = random.randint(1, 2)
            for j in range(num_loans):
                loan = Loan(
                    borrower_id=user.id,
                    loan_type="Personal Loan",
                    amount=random.uniform(50000, 500000),
                    purpose=random.choice(loan_purposes),
                    tenure_months=random.choice([12, 24, 36, 48, 60]),
                    interest_rate=random.uniform(12.0, 18.0),
                    processing_fee=random.uniform(500, 2000),
                    guarantor1_name=f"Guarantor {random.randint(1, 100)}",
                    guarantor1_phone=f"98765432{random.randint(10, 99)}",
                    guarantor1_relationship="Friend",
                    status=random.choice([LoanStatus.PENDING, LoanStatus.APPROVED, LoanStatus.DISBURSED]),
                    applied_at=datetime.utcnow() - timedelta(days=random.randint(10, 120))
                )
                
                if loan.status in [LoanStatus.APPROVED, LoanStatus.DISBURSED]:
                    loan.approved_at = loan.applied_at + timedelta(days=random.randint(3, 15))
                    loan.approved_by = created_users[-1].id  # Admin approves
                    
                if loan.status == LoanStatus.DISBURSED:
                    loan.disbursed_at = loan.approved_at + timedelta(days=random.randint(1, 7))
                    
                db.session.add(loan)
                
        print("   ✅ Created demo loans")
        
        # Create demo service applications
        print("\n🎯 Creating demo service applications...")
        service_types = [
            (ServiceType.FIXED_DEPOSIT, 25000, 12, 8.5),
            (ServiceType.SAVINGS, 5000, None, 4.0),
            (ServiceType.STOCK, 10000, None, None),
            (ServiceType.EMERGENCY_FUND, 15000, None, 3.0),
            (ServiceType.FINANCIAL_ADVISORY, 2500, None, None),
        ]
        
        for user in created_users[:3]:
            # Create 2-3 service applications per user
            num_applications = random.randint(2, 3)
            for i in range(num_applications):
                service_type, base_amount, tenure, interest_rate = random.choice(service_types)
                
                amount = base_amount + random.uniform(-5000, 15000)
                if amount < 1000:
                    amount = 1000
                    
                app_data = {
                    "service_type": service_type.value,
                    "amount": amount,
                    "purpose": f"Demo application for {service_type.value}",
                    "additional_info": "This is a demo service application created for testing purposes."
                }
                
                application = ServiceApplication(
                    user_id=user.id,
                    service_type=service_type,
                    application_data=app_data,
                    amount=amount,
                    tenure_months=tenure,
                    interest_rate=interest_rate,
                    processing_fee=random.uniform(100, 500),
                    status=random.choice([
                        ServiceApplicationStatus.PENDING,
                        ServiceApplicationStatus.APPROVED, 
                        ServiceApplicationStatus.ACTIVE,
                        ServiceApplicationStatus.PAYMENT_PENDING
                    ]),
                    applied_at=datetime.utcnow() - timedelta(days=random.randint(5, 60))
                )
                
                if application.status in [ServiceApplicationStatus.APPROVED, ServiceApplicationStatus.ACTIVE, ServiceApplicationStatus.PAYMENT_PENDING]:
                    application.approved_at = application.applied_at + timedelta(days=random.randint(1, 10))
                    application.approved_by = created_users[-1].id  # Admin approves
                    
                if application.status == ServiceApplicationStatus.ACTIVE:
                    application.activated_at = application.approved_at + timedelta(days=random.randint(1, 5))
                    
                db.session.add(application)
                
        print("   ✅ Created demo service applications")
        
        # Create demo notices
        print("\n📢 Creating demo notices...")
        demo_notices = [
            {
                'title': 'Welcome to Kafal Cooperative Society',
                'content': 'We are pleased to welcome you to our cooperative society. Explore various financial services available to our members.',
                'is_public': True,
                'is_urgent': False
            },
            {
                'title': 'New Fixed Deposit Scheme Launched',
                'content': 'We are excited to announce our new Fixed Deposit scheme with attractive interest rates up to 8.5% per annum. Contact us for more details.',
                'is_public': True,
                'is_urgent': True
            },
            {
                'title': 'Monthly Member Meeting',
                'content': 'Our monthly member meeting is scheduled for the last Saturday of every month at 2:00 PM. All members are encouraged to participate.',
                'is_public': True,
                'is_urgent': False
            }
        ]
        
        admin_user = created_users[-1]  # Admin user
        for notice_data in demo_notices:
            notice = Notice(
                title=notice_data['title'],
                content=notice_data['content'],
                sender_id=admin_user.id,
                is_public=notice_data['is_public'],
                is_urgent=notice_data['is_urgent'],
                created_at=datetime.utcnow() - timedelta(days=random.randint(1, 30))
            )
            db.session.add(notice)
            
        print("   ✅ Created demo notices")
        
        # Create super admin if not exists
        super_admin = User.query.filter_by(email='president@gmail.com').first()
        if not super_admin:
            super_admin = User(
                email='president@gmail.com',
                first_name='President',
                last_name='Admin',
                phone='0000000000',
                address='Cooperative Headquarters',
                city='Kathmandu',
                state='Bagmati',
                pincode='44600',
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                membership_status=MembershipStatus.ACTIVE,
                membership_fee=500.0
            )
            super_admin.set_password('president123')
            db.session.add(super_admin)
            print("   ✅ Created super admin: president@gmail.com / president123")
        
        # Commit all changes
        db.session.commit()
        
        print("\n🎉 Demo data creation completed successfully!")
        print("\n" + "="*60)
        print("📋 DEMO LOGIN CREDENTIALS")
        print("="*60)
        print("👤 Demo Member Login:")
        print("   Email: demo.member@gmail.com")
        print("   Password: member123")
        print("   Features: View balance, apply for loans, manage services")
        print()
        print("👤 Active Member Login:")
        print("   Email: active.member@gmail.com") 
        print("   Password: active123")
        print("   Features: Multiple transactions, loan history")
        print()
        print("👤 Business Owner Login:")
        print("   Email: business.owner@gmail.com")
        print("   Password: business123")
        print("   Features: High income profile, business loans")
        print()
        print("👨‍💼 Admin Login:")
        print("   Email: demo.admin@gmail.com")
        print("   Password: admin123")
        print("   Features: Manage members, approve loans, view reports")
        print()
        print("🏛️ Super Admin Login:")
        print("   Email: president@gmail.com")
        print("   Password: president123")
        print("   Features: Full system access, admin management")
        print("="*60)
        print("\n🌐 Start the server with: python run.py")
        print("📱 Access the application at: http://127.0.0.1:5000")

if __name__ == '__main__':
    create_demo_data()
