from datetime import datetime, timedelta
from enum import Enum
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
import uuid

class OAuthProvider(Enum):
    GOOGLE = 'google'
    EMAIL = 'email'

class UserRole(str, Enum):
    MEMBER = "member"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"

class MembershipStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    PAYMENT_PENDING = "payment_pending"
    ACTIVE = "active"
    REJECTED = "rejected"
    CANCELLED = "cancelled"

class LoanStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DISBURSED = "disbursed"
    CLOSED = "closed"

class TransactionType(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    LOAN_DISBURSEMENT = "loan_disbursement"
    LOAN_PAYMENT = "loan_payment"
    INTEREST_CREDIT = "interest_credit"
    MEMBERSHIP_FEE = "membership_fee"
    STOCK_PURCHASE = "stock_purchase"
    STOCK_DIVIDEND = "stock_dividend"
    SERVICE_FEE = "service_fee"

class PaymentStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    REFUNDED = "refunded"

class ServiceType(str, Enum):
    LOAN = "loan"
    STOCK = "stock"
    FIXED_DEPOSIT = "fixed_deposit"
    SAVINGS = "savings"
    EMERGENCY_FUND = "emergency_fund"
    FINANCIAL_ADVISORY = "financial_advisory"

class ServiceApplicationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAYMENT_PENDING = "payment_pending"
    ACTIVE = "active"
    CLOSED = "closed"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=True)  # Nullable for OAuth users
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    address = db.Column(db.Text)
    city = db.Column(db.String(50))
    state = db.Column(db.String(50))
    pincode = db.Column(db.String(10))
    aadhaar_number = db.Column(db.String(12), unique=True)
    pan_number = db.Column(db.String(10), unique=True)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    marital_status = db.Column(db.String(20))
    occupation = db.Column(db.String(50))
    monthly_income = db.Column(db.Float)
    employer_name = db.Column(db.String(100))
    role = db.Column(db.Enum(UserRole), default=UserRole.MEMBER)
    is_active = db.Column(db.Boolean, default=True)
    membership_status = db.Column(db.Enum(MembershipStatus), default=MembershipStatus.PENDING)
    membership_fee = db.Column(db.Float, default=500.0)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    payment_due_date = db.Column(db.DateTime)
    
    # OAuth fields
    oauth_provider = db.Column(db.Enum(OAuthProvider), default=OAuthProvider.EMAIL)
    oauth_id = db.Column(db.String(255), unique=True, nullable=True)  # Google's user ID
    profile_picture = db.Column(db.String(255))  # URL to profile picture from OAuth
    
    # Account verification
    is_verified = db.Column(db.Boolean, default=False)
    verification_token = db.Column(db.String(100), unique=True, default=lambda: str(uuid.uuid4()))
    verification_sent_at = db.Column(db.DateTime)
    
    # Receipt settings
    receipt_prefix = db.Column(db.String(10), default='KAF')  # Prefix for receipt numbers
    next_receipt_number = db.Column(db.Integer, default=1000)  # Auto-incrementing receipt number
    
    # Document fields
    aadhaar_document = db.Column(db.String(255))  # File path for Aadhaar card
    pan_document = db.Column(db.String(255))      # File path for PAN card
    age_proof_document = db.Column(db.String(255))  # File path for birth cert/10th class cert
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    loans = db.relationship('Loan', foreign_keys='Loan.borrower_id', backref='borrower', lazy=True)
    transactions = db.relationship('Transaction', foreign_keys='Transaction.user_id', backref='user', lazy=True)
    notices_sent = db.relationship('Notice', foreign_keys='Notice.sender_id', backref='sender', lazy=True)
    payments = db.relationship('Payment', backref='member', lazy=True)
    service_applications = db.relationship('ServiceApplication', foreign_keys='ServiceApplication.user_id', backref='applicant', lazy=True)
    payment_logs = db.relationship('PaymentLog', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def total_balance(self):
        deposits = sum([t.amount for t in self.transactions if t.transaction_type == TransactionType.DEPOSIT])
        withdrawals = sum([t.amount for t in self.transactions if t.transaction_type == TransactionType.WITHDRAWAL])
        return deposits - withdrawals

    def approve_membership(self, approved_by_user_id):
        """Approve membership and set payment deadline"""
        self.membership_status = MembershipStatus.PAYMENT_PENDING
        self.approved_by = approved_by_user_id
        self.approved_at = datetime.utcnow()
        # Set payment deadline to 24 hours from approval
        self.payment_due_date = datetime.utcnow() + timedelta(hours=24)

    def is_payment_expired(self):
        """Check if payment deadline has expired"""
        return (self.payment_due_date and 
                datetime.utcnow() > self.payment_due_date and 
                self.membership_status == MembershipStatus.PAYMENT_PENDING)

class AdminRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    employee_id = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(50), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    access_level = db.Column(db.String(20), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    justification = db.Column(db.Text, nullable=False)
    supervisor_email = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    stripe_session_id = db.Column(db.String(255), unique=True)
    stripe_payment_intent_id = db.Column(db.String(255))
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default='INR')
    status = db.Column(db.Enum(PaymentStatus), default=PaymentStatus.PENDING)
    payment_type = db.Column(db.String(50), default='membership_fee')
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)

    def is_expired(self):
        """Check if payment has expired"""
        return self.expires_at and datetime.utcnow() > self.expires_at

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    borrower_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    loan_type = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    purpose = db.Column(db.String(200), nullable=False)
    tenure_months = db.Column(db.Integer, nullable=False)
    interest_rate = db.Column(db.Float, default=16.0)
    processing_fee = db.Column(db.Float)
    guarantor1_name = db.Column(db.String(100))
    guarantor1_phone = db.Column(db.String(15))
    guarantor1_relationship = db.Column(db.String(50))
    guarantor2_name = db.Column(db.String(100))
    guarantor2_phone = db.Column(db.String(15))
    guarantor2_relationship = db.Column(db.String(50))
    status = db.Column(db.Enum(LoanStatus), default=LoanStatus.PENDING)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    disbursed_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)

    @property
    def monthly_emi(self):
        if self.tenure_months > 0:
            principal = self.amount
            rate = self.interest_rate / (12 * 100)
            months = self.tenure_months
            if rate > 0:
                emi = (principal * rate * (1 + rate)**months) / ((1 + rate)**months - 1)
                return round(emi, 2)
            else:
                return round(principal / months, 2)
        return 0

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    transaction_type = db.Column(db.Enum(TransactionType), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    reference_number = db.Column(db.String(50), unique=True)
    loan_id = db.Column(db.Integer, db.ForeignKey('loan.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))

class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    is_public = db.Column(db.Boolean, default=True)
    target_user_id = db.Column(db.Integer, db.ForeignKey('user.id'))  # For private notices
    is_urgent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # Nullable for global notices
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    icon = db.Column(db.String(50), default='fas fa-info-circle')
    is_read = db.Column(db.Boolean, default=False)
    is_global = db.Column(db.Boolean, default=False)  # For global notices
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='notifications')

class ServiceApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_type = db.Column(db.Enum(ServiceType), nullable=False)
    application_data = db.Column(db.JSON, nullable=False)  # Store all form data as JSON
    amount = db.Column(db.Float, nullable=False)
    tenure_months = db.Column(db.Integer)  # For loans, fixed deposits
    interest_rate = db.Column(db.Float)  # For loans, fixed deposits
    status = db.Column(db.Enum(ServiceApplicationStatus), default=ServiceApplicationStatus.PENDING)
    processing_fee = db.Column(db.Float)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    payment_due_date = db.Column(db.DateTime)
    activated_at = db.Column(db.DateTime)  # When payment completed and service activated
    closed_at = db.Column(db.DateTime)  # When service completed/terminated
    notes = db.Column(db.Text)
    
    # Relationships
    payments = db.relationship('PaymentLog', backref='service_application', lazy=True)
    
    def is_payment_expired(self):
        """Check if payment deadline has expired"""
        return (self.payment_due_date and 
                datetime.utcnow() > self.payment_due_date and 
                self.status == ServiceApplicationStatus.PAYMENT_PENDING)
                
    def approve_application(self, approved_by_user_id):
        """Approve application and set payment deadline"""
        self.status = ServiceApplicationStatus.PAYMENT_PENDING
        self.approved_by = approved_by_user_id
        self.approved_at = datetime.utcnow()
        # Set payment deadline to 48 hours from approval
        self.payment_due_date = datetime.utcnow() + timedelta(hours=48)

class PaymentLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_application_id = db.Column(db.Integer, db.ForeignKey('service_application.id'))
    payment_id = db.Column(db.Integer, db.ForeignKey('payment.id'))
    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'))
    amount = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(50))  # credit_card, debit_card, upi, net_banking, etc.
    payment_processor = db.Column(db.String(50))  # stripe, razorpay, etc.
    processor_fee = db.Column(db.Float)
    payment_reference = db.Column(db.String(255))  # External payment reference
    payment_status = db.Column(db.Enum(PaymentStatus), default=PaymentStatus.PENDING)
    payment_type = db.Column(db.String(50), nullable=False)  # service_fee, processing_fee, etc.
    notes = db.Column(db.Text)
    ip_address = db.Column(db.String(50))  # For audit/security
    user_agent = db.Column(db.String(255))  # For audit/security
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    payment = db.relationship('Payment', backref='payment_logs')
    transaction = db.relationship('Transaction', backref='payment_logs')
    
    @property
    def formatted_amount(self):
        return f"₹{self.amount:,.2f}"
