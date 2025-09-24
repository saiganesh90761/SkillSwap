#!/usr/bin/env python3
"""
Create an admin user for Skill Swap
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, User
from werkzeug.security import generate_password_hash
from datetime import datetime

def create_admin_user():
    with app.app_context():
        try:
            # Check if admin user already exists
            existing_admin = User.query.filter_by(email='admin@skillswap.com').first()
            if existing_admin:
                print(f"Admin user already exists: {existing_admin.name} ({existing_admin.email})")
                return existing_admin
            
            # Create admin user
            admin_user = User(
                name='Admin User',
                email='admin@skillswap.com',
                password=generate_password_hash('admin123'),
                is_admin=True,
                is_active=True,
                created_at=datetime.utcnow()
            )
            
            db.session.add(admin_user)
            db.session.commit()
            
            print("✅ Admin user created successfully!")
            print("Email: admin@skillswap.com")
            print("Password: admin123")
            print("Role: Admin")
            
            # Verify the user was created
            created_user = User.query.filter_by(email='admin@skillswap.com').first()
            if created_user:
                print(f"✅ Verification: User {created_user.name} created with ID {created_user.id}")
            else:
                print("❌ Verification failed: User not found after creation")
                
        except Exception as e:
            print(f"❌ Error creating admin user: {e}")
            db.session.rollback()
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    create_admin_user()
