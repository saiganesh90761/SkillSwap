#!/usr/bin/env python3
"""
Test script to verify login functionality
"""

from app import app, db, User
from werkzeug.security import generate_password_hash, check_password_hash

def test_login():
    with app.app_context():
        # Check existing users
        users = User.query.all()
        print(f"Total users in database: {len(users)}")
        
        for user in users:
            print(f"User: {user.name}, Email: {user.email}, Admin: {user.is_admin}, Active: {user.is_active}")
        
        # Create a test user if none exists
        if len(users) == 0:
            print("No users found. Creating test user...")
            test_user = User(
                name='Test User',
                email='test@example.com',
                password=generate_password_hash('password123'),
                is_active=True
            )
            db.session.add(test_user)
            db.session.commit()
            print("Test user created successfully!")
            
            # Verify the user
            created_user = User.query.filter_by(email='test@example.com').first()
            if created_user:
                print(f"Created user: {created_user.name}")
                print(f"Password check: {check_password_hash(created_user.password, 'password123')}")
                print(f"User active: {created_user.is_active}")
            else:
                print("Failed to create user!")
        else:
            # Test login with existing user
            test_user = User.query.filter_by(email='test@example.com').first()
            if test_user:
                print(f"Testing login for: {test_user.name}")
                print(f"Password check: {check_password_hash(test_user.password, 'password123')}")
                print(f"User active: {test_user.is_active}")
            else:
                print("No test user found!")

if __name__ == "__main__":
    test_login()
