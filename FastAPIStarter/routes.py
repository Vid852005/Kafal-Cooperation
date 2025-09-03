from flask import render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from app import app, db
from models import User, AdminRequest, Loan, Transaction, Notice, Notification, Payment, UserRole, LoanStatus, TransactionType, MembershipStatus, PaymentStatus, ServiceApplication, PaymentLog, ServiceType, ServiceApplicationStatus
from datetime import datetime, date, timedelta
import uuid
import re
import stripe
import razorpay
import os

# Configure payment gateways
stripe.api_key = os.environ.get('STRIPE_SECRET_KEY')

# Initialize Razorpay client  
razorpay_client = None
if os.environ.get('RAZORPAY_KEY_ID') and os.environ.get('RAZORPAY_KEY_SECRET'):
    razorpay_client = razorpay.Client(auth=(os.environ.get('RAZORPAY_KEY_ID'), os.environ.get('RAZORPAY_KEY_SECRET')))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/services')
def services():
    return render_template('services.html')

@app.route('/events')
def events():
    return render_template('events.html')

@app.route('/member-login', methods=['GET', 'POST'])
def member_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email, role=UserRole.MEMBER).first()
        
        if user and user.check_password(password) and user.is_active:
            if user.membership_status == MembershipStatus.ACTIVE:
                login_user(user)
                flash('Login successful!', 'success')
                return redirect(url_for('member_dashboard'))
            elif user.membership_status == MembershipStatus.PENDING:
                flash('Your account is pending approval by an admin.', 'warning')
            elif user.membership_status == MembershipStatus.PAYMENT_PENDING:
                if user.is_payment_expired():
                    flash('Your payment deadline has expired. Your membership has been cancelled. Please re-register.', 'error')
                    user.membership_status = MembershipStatus.CANCELLED
                    db.session.commit()
                else:
                    login_user(user)
                    flash('Please complete your membership fee payment to activate your account.', 'warning')
                    return redirect(url_for('payment_page'))
            elif user.membership_status == MembershipStatus.CANCELLED:
                flash('Your membership has been cancelled due to non-payment. Please re-register.', 'error')
            else:
                flash('Invalid email or password.', 'error')
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('member-login.html')

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'

def save_uploaded_file(file, doc_type, user_id):
    """Save uploaded file and return the file path"""
    if file and allowed_file(file.filename):
        # Generate unique filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{user_id}_{doc_type}_{timestamp}_{secure_filename(file.filename)}"
        
        # Create directory path
        upload_path = os.path.join('uploads', 'documents', doc_type)
        os.makedirs(upload_path, exist_ok=True)
        
        # Save file
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        return file_path
    return None

@app.route('/member-register', methods=['GET', 'POST'])
def member_register():
    if request.method == 'POST':
        try:
            # Extract form data
            email = request.form.get('email')
            password = request.form.get('password')
            confirm_password = request.form.get('confirmPassword')
            first_name = request.form.get('firstName')
            last_name = request.form.get('lastName')
            phone = request.form.get('phone')
            address = request.form.get('address')
            city = request.form.get('city')
            state = request.form.get('state')
            pincode = request.form.get('pincode')
            aadhaar = request.form.get('aadhaarNumber')
            pan = request.form.get('panNumber')
            dob_str = request.form.get('dateOfBirth')
            gender = request.form.get('gender')
            marital_status = request.form.get('maritalStatus')
            occupation = request.form.get('occupation')
            monthly_income = request.form.get('monthlyIncome')
            employer = request.form.get('employerName')
            
            # Extract uploaded files
            aadhaar_file = request.files.get('aadhaarDocument')
            pan_file = request.files.get('panDocument')
            age_proof_file = request.files.get('ageProofDocument')
            
            # Validation
            if password != confirm_password:
                flash('Passwords do not match.', 'error')
                return render_template('member-register.html')
            
            if password and len(password) < 8:
                flash('Password must be at least 8 characters long.', 'error')
                return render_template('member-register.html')
            
            # Check if user already exists
            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                if existing_user.membership_status == MembershipStatus.CANCELLED:
                    # Allow re-registration for cancelled users
                    existing_user.membership_status = MembershipStatus.PENDING
                    existing_user.payment_due_date = None
                    existing_user.approved_at = None
                    existing_user.approved_by = None
                    db.session.commit()
                    flash('Your membership has been reactivated and is pending approval.', 'success')
                    return redirect(url_for('member_login'))
                else:
                    flash('Email already registered.', 'error')
                    return render_template('member-register.html')
            
            if aadhaar and User.query.filter_by(aadhaar_number=aadhaar).first():
                flash('Aadhaar number already registered.', 'error')
                return render_template('member-register.html')
            
            # Create new user
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                address=address,
                city=city,
                state=state,
                pincode=pincode,
                aadhaar_number=aadhaar,
                pan_number=pan.upper() if pan else None,
                date_of_birth=datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None,
                gender=gender,
                marital_status=marital_status,
                occupation=occupation,
                monthly_income=float(monthly_income) if monthly_income else None,
                employer_name=employer,
                role=UserRole.MEMBER,
                membership_status=MembershipStatus.PENDING
            )
            user.set_password(password)
            
            db.session.add(user)
            db.session.commit()
            
            # Handle document uploads
            try:
                if aadhaar_file and aadhaar_file.filename:
                    aadhaar_path = save_uploaded_file(aadhaar_file, 'aadhaar', user.id)
                    if aadhaar_path:
                        user.aadhaar_document = aadhaar_path
                
                if pan_file and pan_file.filename:
                    pan_path = save_uploaded_file(pan_file, 'pan', user.id)
                    if pan_path:
                        user.pan_document = pan_path
                
                if age_proof_file and age_proof_file.filename:
                    age_proof_path = save_uploaded_file(age_proof_file, 'age_proof', user.id)
                    if age_proof_path:
                        user.age_proof_document = age_proof_path
                
                db.session.commit()
            except Exception as upload_error:
                app.logger.warning(f"File upload warning: {str(upload_error)}")
                # Continue with registration even if file upload fails
            
            # Create welcome notification
            welcome_notification = Notification(
                user_id=user.id,
                title='Welcome to Kafal Cooperative Society!',
                message='Your account has been created successfully. You can now access all our services.',
                icon='fas fa-user-check'
            )
            db.session.add(welcome_notification)
            db.session.commit()
            
            flash('Registration submitted successfully! Your application is pending admin approval.', 'success')
            return redirect(url_for('member_login'))
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Please try again.', 'error')
            app.logger.error(f"Registration error: {str(e)}")
    
    return render_template('member-register.html')

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).filter(User.role.in_([UserRole.ADMIN, UserRole.SUPER_ADMIN])).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user)
            flash('Admin login successful!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid admin credentials.', 'error')
    
    return render_template('admin-login.html')

@app.route('/admin-register', methods=['GET', 'POST'])
def admin_register():
    if request.method == 'POST':
        try:
            # Create admin request
            admin_request = AdminRequest(
                first_name=request.form.get('firstName'),
                last_name=request.form.get('lastName'),
                email=request.form.get('email'),
                employee_id=request.form.get('employeeId'),
                department=request.form.get('department'),
                position=request.form.get('position'),
                access_level=request.form.get('accessLevel'),
                phone=request.form.get('phone'),
                justification=request.form.get('justification'),
                supervisor_email=request.form.get('supervisor')
            )
            admin_request.set_password(request.form.get('password'))
            
            db.session.add(admin_request)
            db.session.commit()
            flash('Admin access request submitted successfully. You will be notified once approved.', 'success')
            return redirect(url_for('admin_login'))
        except Exception as e:
            db.session.rollback()
            flash('Request submission failed. Please try again.', 'error')
            app.logger.error(f"Admin registration error: {str(e)}")
    
    return render_template('admin-register.html')

@app.route('/member-dashboard')
@login_required
def member_dashboard():
    if current_user.role != UserRole.MEMBER:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Check if payment is expired
    if current_user.is_payment_expired():
        flash('Your payment deadline has expired. Your membership has been cancelled.', 'error')
        current_user.membership_status = MembershipStatus.CANCELLED
        db.session.commit()
        logout_user()
        return redirect(url_for('member_login'))
    
    # Get user's financial data
    loans = Loan.query.filter_by(borrower_id=current_user.id).order_by(Loan.applied_at.desc()).all()
    recent_transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(5).all()
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(5).all()
    
    # Get service applications
    service_applications = ServiceApplication.query.filter_by(user_id=current_user.id).order_by(ServiceApplication.applied_at.desc()).all()
    
    # Get payment logs
    payment_logs = PaymentLog.query.filter_by(user_id=current_user.id).order_by(PaymentLog.created_at.desc()).limit(10).all()
    
    # Calculate statistics
    total_loans = len([l for l in loans if l.status in [LoanStatus.APPROVED, LoanStatus.DISBURSED]])
    active_loans = len([l for l in loans if l.status == LoanStatus.DISBURSED])
    total_loan_amount = sum([l.amount for l in loans if l.status in [LoanStatus.APPROVED, LoanStatus.DISBURSED]])
    
    # Service statistics
    total_services = len(service_applications)
    active_services = len([s for s in service_applications if s.status == ServiceApplicationStatus.ACTIVE])
    pending_payments = len([s for s in service_applications if s.status == ServiceApplicationStatus.PAYMENT_PENDING])
    
    return render_template('member-dashboard.html', 
                         loans=loans, 
                         recent_transactions=recent_transactions,
                         notifications=notifications,
                         service_applications=service_applications,
                         payment_logs=payment_logs,
                         total_loans=total_loans,
                         active_loans=active_loans,
                         total_loan_amount=total_loan_amount,
                         total_services=total_services,
                         active_services=active_services,
                         pending_payments=pending_payments)

@app.route('/admin-dashboard')
@login_required
def admin_dashboard():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Check for expired payments and notify
    expired_payments = User.query.filter(
        User.membership_status == MembershipStatus.PAYMENT_PENDING,
        User.payment_due_date < datetime.utcnow()
    ).all()
    
    expired_count = len(expired_payments)
    if expired_count > 0:
        flash(f'Warning: {expired_count} member(s) have missed their payment deadline.', 'warning')
    
    # Get pending requests and loans
    pending_admin_requests = AdminRequest.query.filter_by(status='pending').order_by(AdminRequest.created_at.desc()).all()
    pending_loans = Loan.query.filter_by(status=LoanStatus.PENDING).order_by(Loan.applied_at.desc()).all()
    pending_members = User.query.filter_by(role=UserRole.MEMBER, membership_status=MembershipStatus.PENDING).order_by(User.created_at.desc()).all()
    recent_members = User.query.filter_by(role=UserRole.MEMBER).order_by(User.created_at.desc()).limit(5).all()
    
    # Statistics
    total_members = User.query.filter_by(role=UserRole.MEMBER).count()
    total_loans = Loan.query.count()
    total_pending_loans = Loan.query.filter_by(status=LoanStatus.PENDING).count()
    total_loan_amount = db.session.query(db.func.sum(Loan.amount)).filter(Loan.status.in_([LoanStatus.APPROVED, LoanStatus.DISBURSED])).scalar() or 0
    
    return render_template('admin-dashboard.html',
                         pending_admin_requests=pending_admin_requests,
                         pending_loans=pending_loans,
                         pending_members=pending_members,
                         recent_members=recent_members,
                         total_members=total_members,
                         total_loans=total_loans,
                         total_pending_loans=total_pending_loans,
                         total_loan_amount=total_loan_amount,
                         expired_payments=expired_payments)

@app.route('/approve-member/<int:member_id>')
@login_required
def approve_member(member_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER:
        flash('Invalid member.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    member.approve_membership(current_user.id)
    db.session.commit()
    
    # Create notification for member
    notification = Notification(
        user_id=member.id,
        title='Membership Approved!',
        message=f'Your membership has been approved. Please complete payment of ₹{member.membership_fee} within 24 hours to activate your account.',
        icon='fas fa-check-circle'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'Member {member.full_name} approved. Payment deadline set for 24 hours.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/reject-member/<int:member_id>')
@login_required
def reject_member(member_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER:
        flash('Invalid member.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    member.membership_status = MembershipStatus.REJECTED
    member.approved_by = current_user.id
    member.approved_at = datetime.utcnow()
    db.session.commit()
    
    # Create notification for member
    notification = Notification(
        user_id=member.id,
        title='Membership Rejected',
        message='Your membership application has been rejected. Please contact the admin for more information.',
        icon='fas fa-times-circle'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'Member {member.full_name} rejected.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/cancel-expired-member/<int:member_id>')
@login_required
def cancel_expired_member(member_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER or not member.is_payment_expired():
        flash('Invalid member or payment not expired.', 'error')
        return redirect(url_for('admin_dashboard'))
    
    member.membership_status = MembershipStatus.CANCELLED
    db.session.commit()
    
    # Create notification for member
    notification = Notification(
        user_id=member.id,
        title='Membership Cancelled',
        message='Your membership has been cancelled due to non-payment within the deadline. You may re-register if you wish to apply again.',
        icon='fas fa-ban'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash(f'Member {member.full_name} cancelled due to expired payment.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/payment')
@login_required
def payment_page():
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.PAYMENT_PENDING:
        flash('Access denied or payment not required.', 'error')
        return redirect(url_for('member_dashboard'))
    
    # Check if payment is expired
    if current_user.is_payment_expired():
        flash('Your payment deadline has expired. Your membership has been cancelled.', 'error')
        current_user.membership_status = MembershipStatus.CANCELLED
        db.session.commit()
        logout_user()
        return redirect(url_for('member_login'))
    
    time_remaining = current_user.payment_due_date - datetime.utcnow()
    return render_template('payment.html', 
                         membership_fee=current_user.membership_fee,
                         time_remaining=time_remaining)

@app.route('/create-checkout-session', methods=['POST'])
@login_required
def create_checkout_session():
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.PAYMENT_PENDING:
        flash('Access denied or payment not required.', 'error')
        return redirect(url_for('member_dashboard'))
    
    # Check if payment is expired
    if current_user.is_payment_expired():
        flash('Your payment deadline has expired.', 'error')
        return redirect(url_for('member_login'))
    
    try:
        # Get domain for success/cancel URLs
        domain = os.environ.get('REPLIT_DEV_DOMAIN', 'localhost:5000') if os.environ.get('REPLIT_DEPLOYMENT') != '' else os.environ.get('REPLIT_DOMAINS', 'localhost:5000').split(',')[0]
        if not domain or not domain.startswith('http'):
            domain = f'https://{domain}' if domain and 'replit' in domain else f'http://{domain or "localhost:5000"}'
        
        # Create payment record
        payment = Payment(
            user_id=current_user.id,
            amount=current_user.membership_fee,
            currency='INR',
            payment_type='membership_fee',
            description=f'Membership fee for {current_user.full_name}',
            expires_at=current_user.payment_due_date
        )
        db.session.add(payment)
        db.session.flush()  # Get the payment ID
        
        # Create Stripe checkout session with supported payment methods in India
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'inr',
                        'product_data': {
                            'name': 'Kafal Cooperative Society Membership Fee',
                            'description': f'Membership fee for {current_user.full_name}',
                        },
                        'unit_amount': int(current_user.membership_fee * 100),  # Amount in paise
                    },
                    'quantity': 1,
                },
            ],
            mode='payment',
            success_url=f'{domain}/payment-success?session_id={{CHECKOUT_SESSION_ID}}',
            cancel_url=f'{domain}/payment-cancel',
            metadata={
                'user_id': current_user.id,
                'payment_id': payment.id,
                'payment_type': 'membership_fee'
            },
            expires_at=int(current_user.payment_due_date.timestamp()),
        )
        
        # Update payment with Stripe session ID
        payment.stripe_session_id = checkout_session.id
        db.session.commit()
        
        return redirect(checkout_session.url, code=303)
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Stripe checkout error: {str(e)}")
        flash('Payment processing error. Please try again.', 'error')
        return redirect(url_for('payment_page'))

@app.route('/payment-success')
@login_required
def payment_success():
    session_id = request.args.get('session_id')
    if not session_id:
        flash('Invalid payment session.', 'error')
        return redirect(url_for('member_dashboard'))
    
    try:
        # Retrieve the session from Stripe
        session = stripe.checkout.Session.retrieve(session_id)
        
        # Find the payment record
        payment = Payment.query.filter_by(stripe_session_id=session_id).first()
        if not payment:
            flash('Payment record not found.', 'error')
            return redirect(url_for('member_dashboard'))
        
        if session.payment_status == 'paid':
            # Update payment status
            payment.status = PaymentStatus.COMPLETED
            payment.completed_at = datetime.utcnow()
            payment.stripe_payment_intent_id = session.payment_intent
            
            # Activate user membership
            user = User.query.get(payment.user_id)
            user.membership_status = MembershipStatus.ACTIVE
            
            # Create transaction record
            transaction = Transaction(
                user_id=user.id,
                transaction_type=TransactionType.MEMBERSHIP_FEE,
                amount=payment.amount,
                description=f'Membership fee payment',
                reference_number=session.payment_intent,
                processed_by=user.id
            )
            
            # Create success notification
            notification = Notification(
                user_id=user.id,
                title='Payment Successful!',
                message=f'Your membership fee payment of ₹{payment.amount} has been processed successfully. Your account is now active!',
                icon='fas fa-check-circle'
            )
            
            db.session.add(transaction)
            db.session.add(notification)
            db.session.commit()
            
            flash('Payment successful! Your membership is now active.', 'success')
        else:
            payment.status = PaymentStatus.FAILED
            db.session.commit()
            flash('Payment was not completed. Please try again.', 'error')
            return redirect(url_for('payment_page'))
        
    except Exception as e:
        app.logger.error(f"Payment success processing error: {str(e)}")
        flash('Error processing payment confirmation.', 'error')
        return redirect(url_for('member_dashboard'))
    
    return render_template('payment-success.html')

@app.route('/payment-cancel')
@login_required
def payment_cancel():
    flash('Payment was cancelled. You can try again anytime before the deadline.', 'warning')
    return render_template('payment-cancel.html')

@app.route('/admin-member-management')
@login_required
def admin_member_management():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Get all members with filters
    status_filter = request.args.get('status', 'all')
    search = request.args.get('search', '')
    
    query = User.query.filter_by(role=UserRole.MEMBER)
    
    if status_filter != 'all':
        if status_filter == 'active':
            query = query.filter(User.membership_status == MembershipStatus.ACTIVE)
        elif status_filter == 'pending':
            query = query.filter(User.membership_status == MembershipStatus.PENDING)
        elif status_filter == 'payment_pending':
            query = query.filter(User.membership_status == MembershipStatus.PAYMENT_PENDING)
        elif status_filter == 'cancelled':
            query = query.filter(User.membership_status == MembershipStatus.CANCELLED)
    
    if search:
        query = query.filter(
            (User.first_name.contains(search)) |
            (User.last_name.contains(search)) |
            (User.email.contains(search))
        )
    
    members = query.order_by(User.created_at.desc()).all()
    
    # Statistics
    total_members = User.query.filter(User.role == UserRole.MEMBER).count()
    active_members = User.query.filter(User.role == UserRole.MEMBER, User.membership_status == MembershipStatus.ACTIVE).count()
    pending_members = User.query.filter(User.role == UserRole.MEMBER, User.membership_status == MembershipStatus.PENDING).count()
    payment_pending = User.query.filter(User.role == UserRole.MEMBER, User.membership_status == MembershipStatus.PAYMENT_PENDING).count()
    
    return render_template('admin-member-management.html',
                         members=members,
                         total_members=total_members,
                         active_members=active_members,
                         pending_members=pending_members,
                         payment_pending=payment_pending,
                         status_filter=status_filter,
                         search=search)

@app.route('/admin-money-management')
@login_required
def admin_money_management():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Get financial statistics
    total_deposits = db.session.query(db.func.sum(Transaction.amount)).filter(
        Transaction.transaction_type.in_([TransactionType.DEPOSIT, TransactionType.MEMBERSHIP_FEE])
    ).scalar() or 0
    
    total_loans_disbursed = db.session.query(db.func.sum(Loan.amount)).filter(
        Loan.status == LoanStatus.DISBURSED
    ).scalar() or 0
    
    total_payments = db.session.query(db.func.sum(Payment.amount)).filter(
        Payment.status == PaymentStatus.COMPLETED
    ).scalar() or 0
    
    # Recent transactions
    recent_transactions = Transaction.query.order_by(Transaction.created_at.desc()).limit(20).all()
    
    # Active loans
    active_loans = Loan.query.filter_by(status=LoanStatus.DISBURSED).order_by(Loan.disbursed_at.desc()).all()
    
    return render_template('admin-money-management.html',
                         total_deposits=total_deposits,
                         total_loans_disbursed=total_loans_disbursed,
                         total_payments=total_payments,
                         recent_transactions=recent_transactions,
                         active_loans=active_loans)

@app.route('/admin-notices')
@login_required
def admin_notices():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Get all global notices
    notices = Notification.query.filter(Notification.is_global == True).order_by(Notification.created_at.desc()).all()
    
    return render_template('admin-notices.html', notices=notices)

@app.route('/post-notice', methods=['POST'])
@login_required
def post_notice():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        # Create global notice (user_id=None means it's a global notice)
        notice = Notification(
            user_id=None,
            title=request.form.get('title'),
            message=request.form.get('message'),
            icon=request.form.get('icon', 'fas fa-bullhorn'),
            is_global=True
        )
        db.session.add(notice)
        db.session.commit()
        
        flash('Notice posted successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error posting notice. Please try again.', 'error')
        app.logger.error(f"Notice posting error: {str(e)}")
    
    return redirect(url_for('admin_notices'))

@app.route('/member-details/<int:member_id>')
@login_required
def member_details(member_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER:
        flash('Invalid member.', 'error')
        return redirect(url_for('admin_member_management'))
    
    # Get member's financial data
    loans = Loan.query.filter_by(borrower_id=member.id).order_by(Loan.applied_at.desc()).all()
    transactions = Transaction.query.filter_by(user_id=member.id).order_by(Transaction.created_at.desc()).limit(10).all()
    notifications = Notification.query.filter_by(user_id=member.id).order_by(Notification.created_at.desc()).limit(5).all()
    
    return render_template('member-details.html',
                         member=member,
                         loans=loans,
                         transactions=transactions,
                         notifications=notifications)

@app.route('/emergency-action/<int:member_id>/<action>')
@login_required
def emergency_action(member_id, action):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER:
        flash('Invalid member.', 'error')
        return redirect(url_for('admin_member_management'))
    
    try:
        if action == 'suspend':
            member.membership_status = MembershipStatus.CANCELLED
            message = f'Account suspended by admin {current_user.full_name} due to emergency action.'
            icon = 'fas fa-ban'
        elif action == 'freeze':
            # For now, we'll use cancelled status - in a full system you'd have a separate frozen status
            member.membership_status = MembershipStatus.CANCELLED
            message = f'Account frozen by admin {current_user.full_name} for security reasons.'
            icon = 'fas fa-snowflake'
        elif action == 'activate':
            member.membership_status = MembershipStatus.ACTIVE
            message = f'Account reactivated by admin {current_user.full_name}.'
            icon = 'fas fa-check-circle'
        else:
            flash('Invalid action.', 'error')
            return redirect(url_for('member_details', member_id=member_id))
        
        # Create notification for member
        notification = Notification(
            user_id=member.id,
            title=f'Account {action.title()}',
            message=message,
            icon=icon
        )
        db.session.add(notification)
        db.session.commit()
        
        flash(f'Emergency action "{action}" applied to {member.full_name}.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error applying emergency action.', 'error')
        app.logger.error(f"Emergency action error: {str(e)}")
    
    return redirect(url_for('member_details', member_id=member_id))

@app.route('/loan-application', methods=['GET', 'POST'])
@login_required
def loan_application():
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.ACTIVE:
        flash('Only active members can apply for loans.', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        try:
            # Create loan application
            loan = Loan(
                borrower_id=current_user.id,
                loan_type=request.form.get('loanType'),
                amount=float(request.form.get('amount')),
                purpose=request.form.get('purpose'),
                tenure_months=int(request.form.get('tenure')),
                guarantor1_name=request.form.get('guarantor1Name'),
                guarantor1_phone=request.form.get('guarantor1Phone'),
                guarantor1_relationship=request.form.get('guarantor1Relationship'),
                guarantor2_name=request.form.get('guarantor2Name'),
                guarantor2_phone=request.form.get('guarantor2Phone'),
                guarantor2_relationship=request.form.get('guarantor2Relationship')
            )
            
            db.session.add(loan)
            db.session.commit()
            
            # Create notification for user
            notification = Notification(
                user_id=current_user.id,
                title='Loan Application Submitted',
                message=f'Your loan application for ₹{loan.amount} has been submitted and is under review.',
                icon='fas fa-file-alt'
            )
            db.session.add(notification)
            db.session.commit()
            
            flash('Loan application submitted successfully!', 'success')
            return redirect(url_for('member_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('Error submitting loan application. Please try again.', 'error')
            app.logger.error(f"Loan application error: {str(e)}")
    
    return render_template('loan-application.html')
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.ACTIVE:
        flash('Access denied. Only active members can apply for loans.', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        try:
            # Create loan application
            loan = Loan(
                borrower_id=current_user.id,
                loan_type=request.form.get('loanType'),
                amount=float(request.form.get('loanAmount') or 0),
                purpose=request.form.get('purpose'),
                tenure_months=int(request.form.get('tenure') or 0),
                guarantor1_name=request.form.get('guarantor1Name'),
                guarantor1_phone=request.form.get('guarantor1Phone'),
                guarantor1_relationship=request.form.get('guarantor1Relationship'),
                guarantor2_name=request.form.get('guarantor2Name'),
                guarantor2_phone=request.form.get('guarantor2Phone'),
                guarantor2_relationship=request.form.get('guarantor2Relationship')
            )
            
            # Calculate processing fee (1% of loan amount)
            loan.processing_fee = loan.amount * 0.01
            
            db.session.add(loan)
            db.session.commit()
            
            # Create notification for user
            notification = Notification(
                user_id=current_user.id,
                title='Loan Application Submitted',
                message=f'Your loan application for ₹{loan.amount:,.2f} has been submitted successfully.',
                icon='fas fa-file-alt'
            )
            db.session.add(notification)
            db.session.commit()
            
            flash('Loan application submitted successfully!', 'success')
            return redirect(url_for('member_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('Application submission failed. Please try again.', 'error')
            app.logger.error(f"Loan application error: {str(e)}")
    
    return render_template('loan-application.html')

# Service Application Routes
@app.route('/apply-service/<service_type>', methods=['GET', 'POST'])
@login_required
def apply_service(service_type):
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.ACTIVE:
        flash('Only active members can apply for services.', 'error')
        return redirect(url_for('member_login'))
    
    # Validate service type
    service_types = {
        'loan': {'name': 'Loan', 'type': ServiceType.LOAN},
        'stock': {'name': 'Stock Investment', 'type': ServiceType.STOCK},
        'fixed_deposit': {'name': 'Fixed Deposit', 'type': ServiceType.FIXED_DEPOSIT},
        'savings': {'name': 'Savings Account', 'type': ServiceType.SAVINGS},
        'emergency_fund': {'name': 'Emergency Fund', 'type': ServiceType.EMERGENCY_FUND},
        'financial_advisory': {'name': 'Financial Advisory', 'type': ServiceType.FINANCIAL_ADVISORY}
    }
    
    if service_type not in service_types:
        flash('Invalid service type.', 'error')
        return redirect(url_for('services'))
    
    service_info = service_types[service_type]
    
    if request.method == 'POST':
        try:
            # Extract form data
            form_data = dict(request.form)
            amount = float(form_data.get('amount', 0))
            
            # Create service application
            application = ServiceApplication(
                user_id=current_user.id,
                service_type=service_info['type'],
                application_data=form_data,
                amount=amount,
                tenure_months=int(form_data.get('tenure', 0)) if form_data.get('tenure') else None
            )
            
            # Set service-specific data
            if service_type == 'loan':
                application.interest_rate = 16.0
                application.processing_fee = amount * 0.01
            elif service_type == 'stock':
                application.processing_fee = 50.0
            elif service_type == 'fixed_deposit':
                tenure = int(form_data.get('tenure', 12))
                rates = {'6': 7.0, '12': 7.5, '24': 8.0, '36': 8.5, '60': 9.0}
                application.interest_rate = rates.get(str(tenure), 7.5)
                application.processing_fee = 0.0
            elif service_type == 'savings':
                application.interest_rate = 6.5 if form_data.get('accountType') == 'premium' else 6.0
                application.processing_fee = 0.0
            elif service_type == 'emergency_fund':
                application.interest_rate = 12.0
                application.processing_fee = amount * 0.005
            elif service_type == 'financial_advisory':
                fee_ranges = {
                    'below_25000': 500, '25000_50000': 800, '50000_100000': 1200,
                    '100000_200000': 1500, 'above_200000': 2000
                }
                income_range = form_data.get('monthlyIncome', 'below_25000')
                application.processing_fee = fee_ranges.get(income_range, 500)
                application.amount = application.processing_fee
            
            db.session.add(application)
            db.session.commit()
            
            # Create notification
            notification = Notification(
                user_id=current_user.id,
                title=f'{service_info["name"]} Application Submitted',
                message=f'Your {service_info["name"].lower()} application has been submitted successfully and is under review.',
                icon='fas fa-file-alt'
            )
            db.session.add(notification)
            db.session.commit()
            
            flash(f'{service_info["name"]} application submitted successfully!', 'success')
            return redirect(url_for('member_dashboard'))
            
        except Exception as e:
            db.session.rollback()
            flash('Error submitting application. Please try again.', 'error')
            app.logger.error(f"Service application error: {str(e)}")
    
    return render_template('service-application.html', 
                         service_type=service_type, 
                         service_name=service_info['name'])

@app.route('/service-payment/<int:application_id>')
@login_required
def service_payment(application_id):
    if current_user.role != UserRole.MEMBER:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    application = ServiceApplication.query.get_or_404(application_id)
    
    if application.user_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('member_dashboard'))
    
    if application.status != ServiceApplicationStatus.PAYMENT_PENDING:
        flash('Payment not required for this application.', 'error')
        return redirect(url_for('member_dashboard'))
    
    # Check if payment is expired
    if application.is_payment_expired():
        flash('Payment deadline has expired.', 'error')
        application.status = ServiceApplicationStatus.REJECTED
        db.session.commit()
        return redirect(url_for('member_dashboard'))
    
    time_remaining = application.payment_due_date - datetime.utcnow()
    return render_template('service-payment.html', 
                         application=application,
                         time_remaining=time_remaining)

@app.route('/create-service-checkout/<int:application_id>', methods=['POST'])
@login_required
def create_service_checkout(application_id):
    if current_user.role != UserRole.MEMBER:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    application = ServiceApplication.query.get_or_404(application_id)
    
    if application.user_id != current_user.id or application.status != ServiceApplicationStatus.PAYMENT_PENDING:
        flash('Invalid application or payment not required.', 'error')
        return redirect(url_for('member_dashboard'))
    
    if application.is_payment_expired():
        flash('Payment deadline has expired.', 'error')
        return redirect(url_for('member_dashboard'))
    
    try:
        # Get domain for success/cancel URLs
        domain = os.environ.get('REPLIT_DEV_DOMAIN', 'localhost:5000') if os.environ.get('REPLIT_DEPLOYMENT') != '' else os.environ.get('REPLIT_DOMAINS', 'localhost:5000').split(',')[0]
        if not domain or not domain.startswith('http'):
            domain = f'https://{domain}' if domain and 'replit' in domain else f'http://{domain or "localhost:5000"}'
        
        # Calculate total amount (service amount + processing fee)
        total_amount = application.amount + (application.processing_fee or 0)
        
        # Create payment record
        payment = Payment(
            user_id=current_user.id,
            amount=total_amount,
            currency='INR',
            payment_type=f'service_{application.service_type}',
            description=f'{application.service_type.title()} service payment for {current_user.full_name}',
            expires_at=application.payment_due_date
        )
        db.session.add(payment)
        db.session.flush()
        
        # Create payment log
        payment_log = PaymentLog(
            user_id=current_user.id,
            service_application_id=application.id,
            payment_id=payment.id,
            amount=total_amount,
            payment_processor='stripe',
            payment_type=f'service_{application.service_type}',
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.add(payment_log)
        
        # Create Stripe checkout session
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'inr',
                        'product_data': {
                            'name': f'Kafal Cooperative - {application.service_type.title()} Service',
                            'description': f'{application.service_type.title()} service payment',
                        },
                        'unit_amount': int(total_amount * 100),
                    },
                    'quantity': 1,
                },
            ],
            mode='payment',
            success_url=f'{domain}/service-payment-success?session_id={{CHECKOUT_SESSION_ID}}',
            cancel_url=f'{domain}/service-payment-cancel',
            metadata={
                'user_id': current_user.id,
                'payment_id': payment.id,
                'application_id': application.id,
                'payment_type': f'service_{application.service_type}'
            },
            expires_at=int(application.payment_due_date.timestamp()),
        )
        
        # Update payment with Stripe session ID
        payment.stripe_session_id = checkout_session.id
        payment_log.payment_reference = checkout_session.id
        db.session.commit()
        
        return redirect(checkout_session.url, code=303)
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Service checkout error: {str(e)}")
        flash('Payment processing error. Please try again.', 'error')
        return redirect(url_for('service_payment', application_id=application_id))

@app.route('/service-payment-success')
@login_required
def service_payment_success():
    session_id = request.args.get('session_id')
    if not session_id:
        flash('Invalid payment session.', 'error')
        return redirect(url_for('member_dashboard'))
    
    try:
        # Retrieve the session from Stripe
        session = stripe.checkout.Session.retrieve(session_id)
        
        # Find the payment record
        payment = Payment.query.filter_by(stripe_session_id=session_id).first()
        if not payment:
            flash('Payment record not found.', 'error')
            return redirect(url_for('member_dashboard'))
        
        if session.payment_status == 'paid':
            # Update payment status
            payment.status = PaymentStatus.COMPLETED
            payment.completed_at = datetime.utcnow()
            payment.stripe_payment_intent_id = session.payment_intent
            
            # Find and activate service application
            application = ServiceApplication.query.filter_by(id=session.metadata.get('application_id')).first()
            if application:
                application.status = ServiceApplicationStatus.ACTIVE
                application.activated_at = datetime.utcnow()
                
                # Update payment log
                payment_log = PaymentLog.query.filter_by(payment_id=payment.id).first()
                if payment_log:
                    payment_log.payment_status = PaymentStatus.COMPLETED
                    payment_log.payment_reference = session.payment_intent
                
                # Create transaction record
                transaction = Transaction(
                    user_id=current_user.id,
                    transaction_type=TransactionType.SERVICE_FEE,
                    amount=payment.amount,
                    description=f'{application.service_type.title()} service payment',
                    reference_number=session.payment_intent,
                    processed_by=current_user.id
                )
                db.session.add(transaction)
                
                # Link transaction to payment log
                if payment_log:
                    payment_log.transaction_id = transaction.id
                
                # Create success notification
                notification = Notification(
                    user_id=current_user.id,
                    title='Service Payment Successful!',
                    message=f'Your {application.service_type.title()} service payment of ₹{payment.amount} has been processed successfully. Your service is now active!',
                    icon='fas fa-check-circle'
                )
                db.session.add(notification)
            
            db.session.commit()
            flash('Payment successful! Your service is now active.', 'success')
        else:
            payment.status = PaymentStatus.FAILED
            # Update payment log
            payment_log = PaymentLog.query.filter_by(payment_id=payment.id).first()
            if payment_log:
                payment_log.payment_status = PaymentStatus.FAILED
            db.session.commit()
            flash('Payment was not completed. Please try again.', 'error')
            return redirect(url_for('member_dashboard'))
        
    except Exception as e:
        app.logger.error(f"Service payment success processing error: {str(e)}")
        flash('Error processing payment confirmation.', 'error')
        return redirect(url_for('member_dashboard'))
    
    return render_template('service-payment-success.html')

@app.route('/service-payment-cancel')
@login_required
def service_payment_cancel():
    flash('Payment was cancelled. You can try again anytime before the deadline.', 'warning')
    return render_template('service-payment-cancel.html')

# Admin Service Management Routes
@app.route('/admin-service-management')
@login_required
def admin_service_management():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Get all service applications with filters
    status_filter = request.args.get('status', 'all')
    service_filter = request.args.get('service', 'all')
    search = request.args.get('search', '')
    
    query = ServiceApplication.query.join(User).filter(User.role == UserRole.MEMBER)
    
    if status_filter != 'all':
        if status_filter == 'pending':
            query = query.filter(ServiceApplication.status == ServiceApplicationStatus.PENDING)
        elif status_filter == 'payment_pending':
            query = query.filter(ServiceApplication.status == ServiceApplicationStatus.PAYMENT_PENDING)
        elif status_filter == 'active':
            query = query.filter(ServiceApplication.status == ServiceApplicationStatus.ACTIVE)
        elif status_filter == 'rejected':
            query = query.filter(ServiceApplication.status == ServiceApplicationStatus.REJECTED)
    
    if service_filter != 'all':
        query = query.filter(ServiceApplication.service_type == ServiceType(service_filter))
    
    if search:
        query = query.filter(
            (User.first_name.contains(search)) |
            (User.last_name.contains(search)) |
            (User.email.contains(search))
        )
    
    applications = query.order_by(ServiceApplication.applied_at.desc()).all()
    
    # Statistics
    total_applications = ServiceApplication.query.count()
    pending_applications = ServiceApplication.query.filter_by(status=ServiceApplicationStatus.PENDING).count()
    active_services = ServiceApplication.query.filter_by(status=ServiceApplicationStatus.ACTIVE).count()
    payment_pending = ServiceApplication.query.filter_by(status=ServiceApplicationStatus.PAYMENT_PENDING).count()
    
    return render_template('admin-service-management.html',
                         applications=applications,
                         total_applications=total_applications,
                         pending_applications=pending_applications,
                         active_services=active_services,
                         payment_pending=payment_pending,
                         status_filter=status_filter,
                         service_filter=service_filter,
                         search=search)

@app.route('/admin-payment-logs')
@login_required
def admin_payment_logs():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    # Get payment logs with filters
    status_filter = request.args.get('status', 'all')
    type_filter = request.args.get('type', 'all')
    
    query = PaymentLog.query.join(User).filter(User.role == UserRole.MEMBER)
    
    if status_filter != 'all':
        query = query.filter(PaymentLog.payment_status == PaymentStatus(status_filter))
    
    if type_filter != 'all':
        query = query.filter(PaymentLog.payment_type.contains(type_filter))
    
    payment_logs = query.order_by(PaymentLog.created_at.desc()).limit(100).all()
    
    # Statistics
    total_payments = PaymentLog.query.count()
    completed_payments = PaymentLog.query.filter_by(payment_status=PaymentStatus.COMPLETED).count()
    total_amount = db.session.query(db.func.sum(PaymentLog.amount)).filter(
        PaymentLog.payment_status == PaymentStatus.COMPLETED
    ).scalar() or 0
    
    return render_template('admin-payment-logs.html',
                         payment_logs=payment_logs,
                         total_payments=total_payments,
                         completed_payments=completed_payments,
                         total_amount=total_amount,
                         status_filter=status_filter,
                         type_filter=type_filter)

@app.route('/approve-service/<int:application_id>')
@login_required
def approve_service(application_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    application = ServiceApplication.query.get_or_404(application_id)
    
    if application.status != ServiceApplicationStatus.PENDING:
        flash('Service application is not in pending status.', 'error')
        return redirect(url_for('admin_service_management'))
    
    try:
        # Approve application and set payment deadline
        application.approve_application(current_user.id)
        db.session.commit()
        
        # Create notification for member
        notification = Notification(
            user_id=application.user_id,
            title=f'{application.service_type.value.replace("_", " ").title()} Application Approved!',
            message=f'Your {application.service_type.value.replace("_", " ").lower()} application has been approved. Please complete payment within 48 hours to activate your service.',
            icon='fas fa-check-circle'
        )
        db.session.add(notification)
        db.session.commit()
        
        flash(f'Service application approved. Payment deadline set for 48 hours.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error approving service application.', 'error')
        app.logger.error(f"Service approval error: {str(e)}")
    
    return redirect(url_for('admin_service_management'))

@app.route('/reject-service/<int:application_id>')
@login_required
def reject_service(application_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    application = ServiceApplication.query.get_or_404(application_id)
    
    if application.status != ServiceApplicationStatus.PENDING:
        flash('Service application is not in pending status.', 'error')
        return redirect(url_for('admin_service_management'))
    
    try:
        application.status = ServiceApplicationStatus.REJECTED
        application.approved_by = current_user.id
        application.approved_at = datetime.utcnow()
        db.session.commit()
        
        # Create notification for member
        notification = Notification(
            user_id=application.user_id,
            title=f'{application.service_type.value.replace("_", " ").title()} Application Rejected',
            message=f'Your {application.service_type.value.replace("_", " ").lower()} application has been rejected. Please contact support for more information.',
            icon='fas fa-times-circle'
        )
        db.session.add(notification)
        db.session.commit()
        
        flash(f'Service application rejected.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error rejecting service application.', 'error')
        app.logger.error(f"Service rejection error: {str(e)}")
    
    return redirect(url_for('admin_service_management'))

@app.route('/download-document/<int:member_id>/<doc_type>')
@login_required
def download_document(member_id, doc_type):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    member = User.query.get_or_404(member_id)
    if member.role != UserRole.MEMBER:
        flash('Invalid member.', 'error')
        return redirect(url_for('admin_member_management'))
    
    # Get the document path based on type
    doc_path = None
    if doc_type == 'aadhaar' and member.aadhaar_document:
        doc_path = member.aadhaar_document
    elif doc_type == 'pan' and member.pan_document:
        doc_path = member.pan_document
    elif doc_type == 'age_proof' and member.age_proof_document:
        doc_path = member.age_proof_document
    
    if not doc_path or not os.path.exists(doc_path):
        flash('Document not found.', 'error')
        return redirect(url_for('member_details', member_id=member_id))
    
    try:
        # Get original filename from the stored path
        filename = os.path.basename(doc_path)
        # Create a more user-friendly filename
        friendly_name = f"{member.full_name}_{doc_type}_{filename.split('_')[-1]}"
        
        return send_file(doc_path, as_attachment=True, download_name=friendly_name)
    except Exception as e:
        app.logger.error(f"Document download error: {str(e)}")
        flash('Error downloading document.', 'error')
        return redirect(url_for('member_details', member_id=member_id))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'success')
    return redirect(url_for('index'))
