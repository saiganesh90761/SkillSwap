#!/usr/bin/env python3
"""
Check the schema of the user table
"""

import sqlite3

def check_schema():
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # Get table schema
        cursor.execute("PRAGMA table_info(user)")
        columns = cursor.fetchall()
        
        print("User table schema:")
        for column in columns:
            print(f"  {column[1]} ({column[2]}) - {'NOT NULL' if column[3] else 'NULL'}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_schema()
