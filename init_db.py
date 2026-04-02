import MySQLdb
import sys

def init_db():
    try:
        # Connect to MySQL (without database first to create it)
        db = MySQLdb.connect(
            host="localhost",
            user="root",
            passwd="gj-22jindal",
            port=3307
        )
        cursor = db.cursor()
        
        # Create database
        cursor.execute("CREATE DATABASE IF NOT EXISTS examproctordb")
        cursor.execute("USE examproctordb")
        
        # Create students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                ID INT AUTO_INCREMENT PRIMARY KEY,
                Name VARCHAR(255) NOT NULL,
                Email VARCHAR(255) NOT NULL UNIQUE,
                Password VARCHAR(255) NOT NULL,
                Role ENUM('STUDENT', 'ADMIN') NOT NULL
            )
        """)
        
        # Seed initial data
        cursor.execute("SELECT * FROM students WHERE Email='admin@test.com'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO students (Name, Email, Password, Role) VALUES (%s, %s, %s, %s)", 
                           ('Admin', 'admin@test.com', 'admin123', 'ADMIN'))
        
        cursor.execute("SELECT * FROM students WHERE Email='student@test.com'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO students (Name, Email, Password, Role) VALUES (%s, %s, %s, %s)", 
                           ('Test Student', 'student@test.com', 'student123', 'STUDENT'))
        
        db.commit()
        print("Database initialized successfully!")
        db.close()
    except Exception as e:
        print(f"Error initializing database: {e}")
        print("Please ensure MySQL is running on port 3307 with the correct credentials.")
        sys.exit(1)

if __name__ == "__main__":
    init_db()
