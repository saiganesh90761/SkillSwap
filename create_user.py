#!/usr/bin/env python3
"""
Create a user for testing login functionality
"""

from app import app, db, User
from werkzeug.security import generate_password_hash

def create_test_user():
    with app.app_context():
        # Create a test user
        test_user = User(
            name='Admin User',
            email='admin@skillswap.com',
            password=generate_password_hash('admin123'),
            is_admin=True,
            is_active=True
        )
        
        try:
            db.session.add(test_user)
            db.session.commit()
            print("✅ Test user created successfully!")
            print("Email: admin@skillswap.com")
            print("Password: admin123")
            print("Admin: Yes")
        except Exception as e:
            print(f"❌ Error creating user: {e}")
            db.session.rollback()

if __name__ == "__main__":
    create_test_user()
