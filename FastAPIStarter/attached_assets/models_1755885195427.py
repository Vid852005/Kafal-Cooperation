from app import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import enum

class UserRole(enum.Enum):
    MEMBER = "member"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"

class MembershipStatus(enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    PAYMENT_PENDING = "payment_pending"
    ACTIVE = "active"
    REJECTED = "rejected"

class LoanStatus(enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DISBURSED = "disbursed"
    CLOSED = "closed"

class TransactionType(enum.Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    LOAN_DISBURSEMENT = "loan_disbursement"
    LOAN_PAYMENT = "loan_payment"
    INTEREST_CREDIT = "interest_credit"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    loans = db.relationship('Loan', foreign_keys='Loan.borrower_id', backref='borrower', lazy=True)
    transactions = db.relationship('Transaction', foreign_keys='Transaction.user_id', backref='user', lazy=True)
    notices_sent = db.relationship('Notice', foreign_keys='Notice.sender_id', backref='sender', lazy=True)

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
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    icon = db.Column(db.String(50), default='fas fa-info-circle')
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='notifications')
