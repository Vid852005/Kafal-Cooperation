"""
Payment Scheduler for Kafal Cooperative Society

This module handles background tasks for monitoring payment deadlines,
sending notifications, and managing expired payments.
"""

import os
import time
import schedule
import logging
from datetime import datetime, timedelta
from app import app, db
from models import User, MembershipStatus, Notification

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('payment_scheduler.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def check_expired_payments():
    """
    Check for expired payment deadlines and update member status.
    This function runs periodically to identify members whose payment
    deadline has expired and updates their status to CANCELLED.
    """
    try:
        with app.app_context():
            # Find members with expired payment deadlines
            expired_members = User.query.filter(
                User.membership_status == MembershipStatus.PAYMENT_PENDING,
                User.payment_due_date <= datetime.utcnow()
            ).all()
            
            if expired_members:
                logger.info(f"Found {len(expired_members)} expired payment deadlines")
                
                for member in expired_members:
                    # Update member status to cancelled
                    member.membership_status = MembershipStatus.CANCELLED
                    
                    # Create notification for the member
                    notification = Notification(
                        user_id=member.id,
                        title='Membership Cancelled - Payment Deadline Expired',
                        message=f'Your membership has been cancelled due to non-payment within the 24-hour deadline. You may re-register if you wish to apply again.',
                        icon='fas fa-ban'
                    )
                    db.session.add(notification)
                    
                    logger.info(f"Cancelled membership for {member.full_name} ({member.email}) - Payment deadline expired")
                
                # Commit all changes
                db.session.commit()
                
                # Create admin notifications
                create_admin_notifications(expired_members)
                
            else:
                logger.info("No expired payment deadlines found")
                
    except Exception as e:
        logger.error(f"Error checking expired payments: {str(e)}")
        db.session.rollback()

def create_admin_notifications(expired_members):
    """
    Create notifications for admin users about expired payments.
    
    Args:
        expired_members (list): List of User objects whose payments expired
    """
    try:
        # Find all admin users
        from models import UserRole
        admin_users = User.query.filter(
            User.role.in_([UserRole.ADMIN, UserRole.SUPER_ADMIN]),
            User.is_active == True
        ).all()
        
        if admin_users and expired_members:
            expired_count = len(expired_members)
            expired_names = [member.full_name for member in expired_members[:5]]  # Show first 5 names
            
            message = f"{expired_count} member(s) have been cancelled due to expired payment deadlines: {', '.join(expired_names)}"
            if expired_count > 5:
                message += f" and {expired_count - 5} others"
            
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    title=f'Payment Deadlines Expired - {expired_count} Members Cancelled',
                    message=message,
                    icon='fas fa-exclamation-triangle'
                )
                db.session.add(notification)
            
            logger.info(f"Created admin notifications for {len(admin_users)} admin users")
            
    except Exception as e:
        logger.error(f"Error creating admin notifications: {str(e)}")

def send_payment_reminders():
    """
    Send reminder notifications to members whose payment deadline is approaching.
    Sends reminders at 12 hours, 6 hours, 2 hours, and 1 hour before deadline.
    """
    try:
        with app.app_context():
            now = datetime.utcnow()
            
            # Define reminder intervals (in hours before deadline)
            reminder_intervals = [12, 6, 2, 1]
            
            for hours in reminder_intervals:
                # Find members whose deadline is exactly X hours away (within 5-minute window)
                target_time = now + timedelta(hours=hours)
                window_start = target_time - timedelta(minutes=2.5)
                window_end = target_time + timedelta(minutes=2.5)
                
                members_to_remind = User.query.filter(
                    User.membership_status == MembershipStatus.PAYMENT_PENDING,
                    User.payment_due_date >= window_start,
                    User.payment_due_date <= window_end
                ).all()
                
                for member in members_to_remind:
                    # Check if reminder already sent (avoid duplicate reminders)
                    existing_reminder = Notification.query.filter(
                        Notification.user_id == member.id,
                        Notification.title.contains(f'{hours} Hour Payment Reminder'),
                        Notification.created_at >= now - timedelta(minutes=10)
                    ).first()
                    
                    if not existing_reminder:
                        urgency_message = get_urgency_message(hours)
                        
                        notification = Notification(
                            user_id=member.id,
                            title=f'{hours} Hour Payment Reminder',
                            message=f'{urgency_message} Your membership fee payment of ₹{member.membership_fee} is due in {hours} hour(s). Please complete your payment to activate your membership.',
                            icon='fas fa-clock'
                        )
                        db.session.add(notification)
                        
                        logger.info(f"Sent {hours}-hour reminder to {member.full_name} ({member.email})")
            
            db.session.commit()
            
    except Exception as e:
        logger.error(f"Error sending payment reminders: {str(e)}")
        db.session.rollback()

def get_urgency_message(hours):
    """
    Get appropriate urgency message based on hours remaining.
    
    Args:
        hours (int): Hours remaining until deadline
        
    Returns:
        str: Urgency message
    """
    if hours <= 1:
        return "⚠️ URGENT:"
    elif hours <= 2:
        return "🔔 Important:"
    elif hours <= 6:
        return "⏰ Reminder:"
    else:
        return "📋 Payment Due:"

def cleanup_old_notifications():
    """
    Clean up old notifications to prevent database bloat.
    Removes notifications older than 30 days.
    """
    try:
        with app.app_context():
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            old_notifications = Notification.query.filter(
                Notification.created_at < cutoff_date
            ).all()
            
            if old_notifications:
                for notification in old_notifications:
                    db.session.delete(notification)
                
                db.session.commit()
                logger.info(f"Cleaned up {len(old_notifications)} old notifications")
            else:
                logger.info("No old notifications to clean up")
                
    except Exception as e:
        logger.error(f"Error cleaning up notifications: {str(e)}")
        db.session.rollback()

def generate_daily_report():
    """
    Generate daily report of payment status for admin monitoring.
    """
    try:
        with app.app_context():
            # Count members by payment status
            pending_payments = User.query.filter(
                User.membership_status == MembershipStatus.PAYMENT_PENDING
            ).count()
            
            expired_today = User.query.filter(
                User.membership_status == MembershipStatus.CANCELLED,
                User.updated_at >= datetime.utcnow() - timedelta(days=1)
            ).count()
            
            completed_today = User.query.filter(
                User.membership_status == MembershipStatus.ACTIVE,
                User.updated_at >= datetime.utcnow() - timedelta(days=1)
            ).count()
            
            # Create admin notification with daily summary
            from models import UserRole
            admin_users = User.query.filter(
                User.role.in_([UserRole.ADMIN, UserRole.SUPER_ADMIN]),
                User.is_active == True
            ).all()
            
            report_message = f"Daily Payment Report: {pending_payments} pending payments, {completed_today} completed today, {expired_today} expired today."
            
            for admin in admin_users:
                notification = Notification(
                    user_id=admin.id,
                    title='Daily Payment Status Report',
                    message=report_message,
                    icon='fas fa-chart-bar'
                )
                db.session.add(notification)
            
            db.session.commit()
            logger.info(f"Generated daily report: {report_message}")
            
    except Exception as e:
        logger.error(f"Error generating daily report: {str(e)}")
        db.session.rollback()

def run_scheduler():
    """
    Set up and run the scheduled tasks.
    """
    logger.info("Starting Payment Scheduler for Kafal Cooperative Society")
    
    # Schedule tasks
    schedule.every(5).minutes.do(check_expired_payments)
    schedule.every(5).minutes.do(send_payment_reminders)
    schedule.every().day.at("09:00").do(generate_daily_report)
    schedule.every().week.do(cleanup_old_notifications)
    
    logger.info("Scheduled tasks:")
    logger.info("- Check expired payments: Every 5 minutes")
    logger.info("- Send payment reminders: Every 5 minutes")
    logger.info("- Generate daily report: Daily at 9:00 AM")
    logger.info("- Cleanup old notifications: Weekly")
    
    # Run scheduler
    while True:
        try:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
        except KeyboardInterrupt:
            logger.info("Payment scheduler stopped by user")
            break
        except Exception as e:
            logger.error(f"Error in scheduler loop: {str(e)}")
            time.sleep(60)  # Continue after error

def run_once_check():
    """
    Run a one-time check of expired payments.
    Useful for testing or manual execution.
    """
    logger.info("Running one-time payment expiration check...")
    check_expired_payments()
    send_payment_reminders()
    logger.info("One-time check completed")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "once":
        # Run once for testing
        run_once_check()
    else:
        # Run scheduler continuously
        run_scheduler()
