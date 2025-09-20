import pymysql
import os

# Import the Flask app and models from app.py
from app import app, db, User, Book, Skill, Message

# MySQL Configuration
MYSQL_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'saiganesh',
    'database': 'skillswap'
}

def create_database():
    """Create the database if it doesn't exist"""
    try:
        # Connect to MySQL server without specifying database
        connection = pymysql.connect(
            host=MYSQL_CONFIG['host'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['password']
        )
        
        with connection.cursor() as cursor:
            # Create database if it doesn't exist
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {MYSQL_CONFIG['database']}")
            print(f"Database '{MYSQL_CONFIG['database']}' created successfully or already exists")
        
        connection.close()
            
    except Exception as e:
        print(f"Error creating database: {e}")
        return False
    
    return True

def create_tables():
    """Create all tables using SQLAlchemy"""
    try:
        with app.app_context():
            # Create all tables
            db.create_all()
            print("All tables created successfully!")
            
            # Show created tables
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"Created tables: {tables}")
            
    except Exception as e:
        print(f"Error creating tables: {e}")
        return False
    
    return True

if __name__ == '__main__':
    print("Setting up MySQL database for Skill Swap...")
    
    # Step 1: Create database
    if create_database():
        print("✓ Database creation completed")
    else:
        print("✗ Database creation failed")
        exit(1)
    
    # Step 2: Create tables
    if create_tables():
        print("✓ Table creation completed")
        print("\nDatabase setup completed successfully!")
        print("You can now check the tables in MySQL using:")
        print("mysql -u root -p")
        print("use skillswap;")
        print("show tables;")
    else:
        print("✗ Table creation failed")
        exit(1)
