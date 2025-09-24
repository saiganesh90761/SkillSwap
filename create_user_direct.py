#!/usr/bin/env python3
"""
Create a user directly in the SQLite database
"""

import sqlite3
from werkzeug.security import generate_password_hash
from datetime import datetime

def create_user_direct():
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # Create user directly
        hashed_password = generate_password_hash('admin123')
        current_time = datetime.utcnow().isoformat()
        
        cursor.execute('''
            INSERT INTO user (name, email, password, is_admin, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', ('Admin User', 'admin@skillswap.com', hashed_password, True, True, current_time))
        
        conn.commit()
        conn.close()
        
        print("✅ User created directly in database!")
        print("Email: admin@skillswap.com")
        print("Password: admin123")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    create_user_direct()
