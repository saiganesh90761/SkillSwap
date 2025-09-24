#!/usr/bin/env python3
"""
Script to create an admin user for Skill Swap
Run this script to create your first admin user
"""

from app import app, db, User
from werkzeug.security import generate_password_hash
from datetime import datetime

def create_admin_user():
    """Create an admin user"""
    with app.app_context():
        # Check if any admin users already exist
        existing_admin = User.query.filter_by(is_admin=True).first()
        if existing_admin:
            print(f"Admin user already exists: {existing_admin.name} ({existing_admin.email})")
            return existing_admin
        
        # Create admin user
        admin_email = input("Enter admin email: ").strip()
        admin_name = input("Enter admin name: ").strip()
        admin_password = input("Enter admin password: ").strip()
        
        if not admin_email or not admin_name or not admin_password:
            print("All fields are required!")
            return None
        
        # Check if user with this email already exists
        existing_user = User.query.filter_by(email=admin_email).first()
        if existing_user:
            print(f"User with email {admin_email} already exists. Making them admin...")
            existing_user.is_admin = True
            existing_user.is_active = True
            db.session.commit()
            print(f"User {existing_user.name} is now an admin!")
            return existing_user
        
        # Create new admin user
        admin_user = User(
            name=admin_name,
            email=admin_email,
            password=generate_password_hash(admin_password),
            is_admin=True,
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        try:
            db.session.add(admin_user)
            db.session.commit()
            print(f"Admin user created successfully!")
            print(f"Name: {admin_name}")
            print(f"Email: {admin_email}")
            print(f"Password: {admin_password}")
            print("\nYou can now login to the admin panel at: http://127.0.0.1:5000/admin")
            return admin_user
        except Exception as e:
            db.session.rollback()
            print(f"Error creating admin user: {e}")
            return None

def list_all_users():
    """List all users in the system"""
    with app.app_context():
        users = User.query.all()
        if not users:
            print("No users found in the system.")
            return
        
        print("\nAll users in the system:")
        print("-" * 60)
        for user in users:
            admin_status = "ADMIN" if user.is_admin else "USER"
            active_status = "ACTIVE" if user.is_active else "INACTIVE"
            print(f"ID: {user.id} | Name: {user.name} | Email: {user.email} | Role: {admin_status} | Status: {active_status}")

def make_user_admin():
    """Make an existing user an admin"""
    with app.app_context():
        email = input("Enter user email to make admin: ").strip()
        user = User.query.filter_by(email=email).first()
        
        if not user:
            print(f"User with email {email} not found!")
            return
        
        if user.is_admin:
            print(f"User {user.name} is already an admin!")
            return
        
        user.is_admin = True
        db.session.commit()
        print(f"User {user.name} is now an admin!")

if __name__ == '__main__':
    print("Skill Swap Admin User Management")
    print("=" * 40)
    
    while True:
        print("\nOptions:")
        print("1. Create new admin user")
        print("2. List all users")
        print("3. Make existing user admin")
        print("4. Exit")
        
        choice = input("\nEnter your choice (1-4): ").strip()
        
        if choice == '1':
            create_admin_user()
        elif choice == '2':
            list_all_users()
        elif choice == '3':
            make_user_admin()
        elif choice == '4':
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please try again.")
