# Overview

Kafal Cooperative Society is a comprehensive web-based cooperative banking management system built with Flask. The application serves as a digital platform for managing member accounts, loan applications, payment processing, and administrative operations for a cooperative society. The system handles member registration workflows, loan management, payment processing through Stripe, and multi-tiered user roles with authentication.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Template Engine**: Jinja2 templating with Flask for server-side rendering
- **UI Framework**: Bootstrap 5 with custom dark theme for responsive design
- **Icons**: Font Awesome 6 for comprehensive iconography  
- **JavaScript**: Client-side functionality for payment processing and real-time countdown timers
- **Responsive Design**: Mobile-first approach with Bootstrap grid system

## Backend Architecture
- **Web Framework**: Flask with SQLAlchemy ORM for database operations
- **Authentication**: Flask-Login for session management with role-based access control
- **Password Security**: Werkzeug for secure password hashing and verification
- **Database Models**: Comprehensive entity relationships including Users, Loans, Transactions, and Notifications
- **User Roles**: Enum-based role system supporting MEMBER, ADMIN, and SUPER_ADMIN roles
- **Background Tasks**: Payment scheduler module for monitoring payment deadlines and automated notifications

## Data Storage Solutions
- **Primary Database**: SQLite for development with PostgreSQL configuration for production
- **ORM**: SQLAlchemy with connection pooling, health checks, and declarative base
- **Schema Design**: Complex entity relationships with proper foreign key constraints
- **Data Integrity**: Enum-based status tracking for memberships, loans, and payments
- **Transaction Management**: Comprehensive transaction history with multiple transaction types

## Authentication and Authorization
- **Session Management**: Flask-Login with secure session handling and user loader functions
- **Multi-tier Access Control**: Different permission levels for members, admins, and super admins
- **Password Security**: Secure password hashing using Werkzeug utilities
- **Membership Workflow**: Registration approval process with payment verification

## Core Business Logic
- **Member Management**: Complete registration workflow with admin approval and payment processing
- **Loan System**: Application, approval, disbursement, and repayment tracking with multiple loan types
- **Payment Processing**: Membership fee collection with deadline monitoring and automatic status updates
- **Financial Operations**: Account balance tracking, transaction history, and EMI calculations
- **Notification System**: Automated alerts for payment deadlines, loan status updates, and administrative notices

# External Dependencies

## Payment Processing
- **Stripe**: Primary payment gateway for membership fee collection and transaction processing
- **API Integration**: Secure Stripe API integration with webhook support for payment status updates

## Frontend Dependencies
- **Bootstrap 5**: CSS framework with custom dark theme implementation
- **Font Awesome 6**: Icon library for consistent UI elements
- **CDN Resources**: External CDN links for CSS and JavaScript libraries

## Development Tools
- **ProxyFix Middleware**: Werkzeug middleware for handling reverse proxy headers in production
- **Schedule Library**: Python scheduling library for background payment monitoring tasks
- **Logging**: Built-in Python logging for application monitoring and debugging

## Database Support
- **SQLAlchemy**: ORM with support for multiple database backends
- **Database Flexibility**: Configured for SQLite development with production PostgreSQL support
- **Connection Management**: Pool recycling and pre-ping validation for reliable database connections