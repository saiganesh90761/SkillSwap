#!/usr/bin/env python3
"""
Check database tables and users
"""

import sqlite3

def check_database():
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        print("Tables in database:")
        for table in tables:
            print(f"  - {table[0]}")
        
        # Check users table if it exists
        if ('user',) in tables:
            cursor.execute("SELECT COUNT(*) FROM user")
            user_count = cursor.fetchone()[0]
            print(f"\nTotal users: {user_count}")
            
            if user_count > 0:
                cursor.execute("SELECT name, email, is_admin, is_active FROM user")
                users = cursor.fetchall()
                print("\nUsers:")
                for user in users:
                    print(f"  - {user[0]} ({user[1]}) - Admin: {user[2]}, Active: {user[3]}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_database()
