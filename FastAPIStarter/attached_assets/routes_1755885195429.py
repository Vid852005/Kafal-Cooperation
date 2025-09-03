from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import app, db
from models import User, AdminRequest, Loan, Transaction, Notice, Notification, UserRole, LoanStatus, TransactionType, MembershipStatus
from datetime import datetime, date, timedelta
import uuid
import re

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
        
        if user and user.check_password(password) and user.is_active and user.membership_status == MembershipStatus.ACTIVE:
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('member_dashboard'))
        else:
            if user and user.membership_status == MembershipStatus.PENDING:
                flash('Your account is pending approval by an admin.', 'warning')
            elif user and user.membership_status == MembershipStatus.PAYMENT_PENDING:
                flash('Your membership fee payment is pending. Please complete payment to access your account.', 'warning')
            else:
                flash('Invalid email or password.', 'error')
    
    return render_template('member-login.html')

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
            
            # Validation
            if password != confirm_password:
                flash('Passwords do not match.', 'error')
                return render_template('member-register.html')
            
            if password and len(password) < 8:
                flash('Password must be at least 8 characters long.', 'error')
                return render_template('member-register.html')
            
            # Check if user already exists
            if User.query.filter_by(email=email).first():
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
    
    # Get user's financial data
    loans = Loan.query.filter_by(borrower_id=current_user.id).order_by(Loan.applied_at.desc()).all()
    recent_transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(5).all()
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(5).all()
    
    # Calculate statistics
    total_loans = len([l for l in loans if l.status in [LoanStatus.APPROVED, LoanStatus.DISBURSED]])
    active_loans = len([l for l in loans if l.status == LoanStatus.DISBURSED])
    total_loan_amount = sum([l.amount for l in loans if l.status in [LoanStatus.APPROVED, LoanStatus.DISBURSED]])
    
    return render_template('member-dashboard.html', 
                         loans=loans, 
                         recent_transactions=recent_transactions,
                         notifications=notifications,
                         total_loans=total_loans,
                         active_loans=active_loans,
                         total_loan_amount=total_loan_amount)

@app.route('/admin-dashboard')
@login_required
def admin_dashboard():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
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
                         total_loan_amount=total_loan_amount)

@app.route('/loan-application', methods=['GET', 'POST'])
@login_required
def loan_application():
    if current_user.role != UserRole.MEMBER:
        flash('Access denied.', 'error')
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

@app.route('/approve-loan/<int:loan_id>')
@login_required
def approve_loan(loan_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        loan = Loan.query.get_or_404(loan_id)
        loan.status = LoanStatus.APPROVED
        loan.approved_by = current_user.id
        loan.approved_at = datetime.utcnow()
        
        # Create notification for borrower
        notification = Notification(
            user_id=loan.borrower_id,
            title='Loan Approved!',
            message=f'Your loan application for ₹{loan.amount:,.2f} has been approved.',
            icon='fas fa-check-circle'
        )
        
        db.session.add(notification)
        db.session.commit()
        flash('Loan approved successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to approve loan.', 'error')
        app.logger.error(f"Loan approval error: {str(e)}")
    
    return redirect(url_for('admin_dashboard'))

@app.route('/reject-loan/<int:loan_id>')
@login_required
def reject_loan(loan_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        loan = Loan.query.get_or_404(loan_id)
        loan.status = LoanStatus.REJECTED
        loan.approved_by = current_user.id
        loan.approved_at = datetime.utcnow()
        
        # Create notification for borrower
        notification = Notification(
            user_id=loan.borrower_id,
            title='Loan Application Update',
            message=f'Your loan application for ₹{loan.amount:,.2f} requires additional review.',
            icon='fas fa-exclamation-triangle'
        )
        
        db.session.add(notification)
        db.session.commit()
        flash('Loan status updated.', 'info')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update loan status.', 'error')
        app.logger.error(f"Loan rejection error: {str(e)}")
    
    return redirect(url_for('admin_dashboard'))

@app.route('/approve-admin/<int:request_id>')
@login_required
def approve_admin_request(request_id):
    if current_user.role != UserRole.SUPER_ADMIN:
        flash('Access denied. Only super admins can approve admin requests.', 'error')
        return redirect(url_for('index'))
    
    try:
        admin_request = AdminRequest.query.get_or_404(request_id)
        
        # Create new admin user
        admin_user = User(
            email=admin_request.email,
            first_name=admin_request.first_name,
            last_name=admin_request.last_name,
            phone=admin_request.phone,
            role=UserRole.ADMIN if admin_request.access_level != 'super' else UserRole.SUPER_ADMIN
        )
        admin_user.password_hash = admin_request.password_hash
        
        admin_request.status = 'approved'
        admin_request.approved_by = current_user.id
        admin_request.approved_at = datetime.utcnow()
        
        db.session.add(admin_user)
        db.session.commit()
        flash('Admin request approved successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to approve admin request.', 'error')
        app.logger.error(f"Admin approval error: {str(e)}")
    
    return redirect(url_for('admin_dashboard'))

@app.route('/reject-admin/<int:request_id>')
@login_required
def reject_admin_request(request_id):
    if current_user.role != UserRole.SUPER_ADMIN:
        flash('Access denied. Only super admins can reject admin requests.', 'error')
        return redirect(url_for('index'))
    
    try:
        admin_request = AdminRequest.query.get_or_404(request_id)
        admin_request.status = 'rejected'
        admin_request.approved_by = current_user.id
        admin_request.approved_at = datetime.utcnow()
        
        db.session.commit()
        flash('Admin request rejected.', 'info')
    except Exception as e:
        db.session.rollback()
        flash('Failed to reject admin request.', 'error')
        app.logger.error(f"Admin rejection error: {str(e)}")
    
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/api/notifications')
@login_required
def get_notifications():
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(10).all()
    return jsonify([{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'icon': n.icon,
        'is_read': n.is_read,
        'created_at': n.created_at.strftime('%Y-%m-%d %H:%M')
    } for n in notifications])

@app.route('/api/mark-notification-read/<int:notification_id>')
@login_required
def mark_notification_read(notification_id):
    try:
        notification = Notification.query.filter_by(id=notification_id, user_id=current_user.id).first()
        if notification:
            notification.is_read = True
            db.session.commit()
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Notification not found'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/mark-all-notifications-read')
@login_required
def mark_all_notifications_read():
    try:
        notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).all()
        for notification in notifications:
            notification.is_read = True
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/approve-member/<int:user_id>')
@login_required
def approve_member(user_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        member = User.query.get_or_404(user_id)
        member.membership_status = MembershipStatus.PAYMENT_PENDING
        member.approved_by = current_user.id
        member.approved_at = datetime.utcnow()
        member.payment_due_date = datetime.utcnow() + timedelta(hours=24)
        
        # Create notification for member
        notification = Notification(
            user_id=member.id,
            title='Membership Approved!',
            message=f'Your membership has been approved. Please pay the membership fee of ₹{member.membership_fee:.2f} within 24 hours to activate your account.',
            icon='fas fa-check-circle'
        )
        
        db.session.add(notification)
        db.session.commit()
        flash(f'Member {member.full_name} approved successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to approve member.', 'error')
        app.logger.error(f'Member approval error: {str(e)}')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/reject-member/<int:user_id>')
@login_required
def reject_member(user_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        member = User.query.get_or_404(user_id)
        member.membership_status = MembershipStatus.REJECTED
        member.approved_by = current_user.id
        member.approved_at = datetime.utcnow()
        
        # Create notification for member
        notification = Notification(
            user_id=member.id,
            title='Membership Application Update',
            message='Your membership application requires additional documentation. Please contact our office for more details.',
            icon='fas fa-exclamation-triangle'
        )
        
        db.session.add(notification)
        db.session.commit()
        flash(f'Member {member.full_name} application updated.', 'info')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update member application.', 'error')
        app.logger.error(f'Member rejection error: {str(e)}')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/complete-payment', methods=['POST'])
@login_required
def complete_payment():
    if current_user.role != UserRole.MEMBER or current_user.membership_status != MembershipStatus.PAYMENT_PENDING:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    try:
        # Simulate payment completion
        current_user.membership_status = MembershipStatus.ACTIVE
        
        # Create payment transaction record
        transaction = Transaction(
            user_id=current_user.id,
            transaction_type=TransactionType.DEPOSIT,
            amount=current_user.membership_fee,
            description='Membership Fee Payment',
            reference_number=f'MF{datetime.utcnow().strftime("%Y%m%d%H%M%S")}{current_user.id}'
        )
        
        # Create success notification
        notification = Notification(
            user_id=current_user.id,
            title='Payment Successful!',
            message='Your membership fee payment has been processed successfully. Welcome to Kafal Cooperative Society!',
            icon='fas fa-credit-card'
        )
        
        db.session.add(transaction)
        db.session.add(notification)
        db.session.commit()
        flash('Payment successful! Your membership is now active.', 'success')
        return redirect(url_for('member_dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('Payment processing failed. Please try again.', 'error')
        app.logger.error(f'Payment error: {str(e)}')
        return redirect(url_for('member_login'))

@app.route('/manage-users')
@login_required
def manage_users():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    members = User.query.filter_by(role=UserRole.MEMBER).order_by(User.created_at.desc()).all()
    return render_template('manage-users.html', members=members)

@app.route('/post-notice', methods=['GET', 'POST'])
@login_required
def post_notice():
    if current_user.role not in [UserRole.ADMIN, UserRole.SUPER_ADMIN]:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        try:
            title = request.form.get('title')
            content = request.form.get('content')
            is_urgent = request.form.get('urgent') == 'on'
            target_user_id = request.form.get('target_user')
            
            notice = Notice(
                title=title,
                content=content,
                sender_id=current_user.id,
                is_public=not target_user_id,
                target_user_id=int(target_user_id) if target_user_id else None,
                is_urgent=is_urgent
            )
            
            db.session.add(notice)
            
            # Create notifications for relevant users
            if target_user_id:
                # Private notice - notify specific user
                notification = Notification(
                    user_id=int(target_user_id),
                    title=f'New Notice: {title}',
                    message=content[:100] + ('...' if len(content) > 100 else ''),
                    icon='fas fa-bullhorn'
                )
                db.session.add(notification)
            else:
                # Public notice - notify all active members
                active_members = User.query.filter_by(role=UserRole.MEMBER, membership_status=MembershipStatus.ACTIVE).all()
                for member in active_members:
                    notification = Notification(
                        user_id=member.id,
                        title=f'New Notice: {title}',
                        message=content[:100] + ('...' if len(content) > 100 else ''),
                        icon='fas fa-bullhorn'
                    )
                    db.session.add(notification)
            
            db.session.commit()
            flash('Notice posted successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to post notice.', 'error')
            app.logger.error(f'Notice posting error: {str(e)}')
    
    # Get all active members for the dropdown
    members = User.query.filter_by(role=UserRole.MEMBER, membership_status=MembershipStatus.ACTIVE).all()
    return render_template('post-notice.html', members=members)
