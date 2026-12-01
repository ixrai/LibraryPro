
"""
database.py
-----------
Handles SQLite database connection, table creation, admin
authentication initialization, and demo data seeding.
"""

import os
import sqlite3
from datetime import date, timedelta

from werkzeug.security import generate_password_hash


# ---------------------------------------------------------
# DATABASE CONFIGURATION
# ---------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_DIR, "library.db")


# ---------------------------------------------------------
# DATABASE CONNECTION
# ---------------------------------------------------------

def get_db_connection():
    """Create and return a SQLite database connection."""

    os.makedirs(DATABASE_DIR, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    return conn


# ---------------------------------------------------------
# CREATE DATABASE TABLES
# ---------------------------------------------------------

def create_tables(conn):
    """Create the four core database tables."""

    cursor = conn.cursor()

    # 1. Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT 'Head Librarian',
            email TEXT NOT NULL DEFAULT 'admin@library.edu',
            role TEXT NOT NULL DEFAULT 'Librarian',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 2. Books table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            book_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            isbn TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            publisher TEXT NOT NULL,
            publication_year INTEGER NOT NULL
                CHECK(publication_year >= 1000 AND publication_year <= 2100),
            total_quantity INTEGER NOT NULL
                CHECK(total_quantity >= 0),
            available_quantity INTEGER NOT NULL
                CHECK(available_quantity >= 0
                AND available_quantity <= total_quantity),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 3. Students table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            roll_number TEXT NOT NULL UNIQUE,
            course TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL,
            registration_date TEXT NOT NULL
        );
    """)

    # 4. Issued books table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS issued_books (
            issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            return_date TEXT,
            status TEXT NOT NULL DEFAULT 'Issued'
                CHECK(status IN ('Issued', 'Returned')),
            fine_amount REAL NOT NULL DEFAULT 0.0,

            FOREIGN KEY (student_id)
                REFERENCES students(student_id) ON DELETE CASCADE,

            FOREIGN KEY (book_id)
                REFERENCES books(book_id) ON DELETE CASCADE
        );
    """)

    conn.commit()


# ---------------------------------------------------------
# ADMIN ACCOUNT MANAGEMENT
# ---------------------------------------------------------

def sync_admin_account(cursor):
    """
    Create admin account if missing.
    Always synchronize its password with ADMIN_PASSWORD.
    """

    admin_password = os.environ.get("ADMIN_PASSWORD")

    if not admin_password:
        raise RuntimeError(
            "ADMIN_PASSWORD environment variable is missing. "
            "Configure it in Render Environment settings."
        )

    if len(admin_password) < 8:
        raise RuntimeError(
            "ADMIN_PASSWORD must contain at least 8 characters."
        )

    password_hash = generate_password_hash(admin_password)

    existing_admin = cursor.execute(
        "SELECT id FROM users WHERE username = ?",
        ("admin",)
    ).fetchone()

    if existing_admin:

        cursor.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE username = ?
            """,
            (password_hash, "admin")
        )

        print("Admin password synchronized successfully.")

    else:

        cursor.execute(
            """
            INSERT INTO users (
                username,
                password_hash,
                full_name,
                email,
                role
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "admin",
                password_hash,
                "Head Librarian",
                "admin@library.edu",
                "Chief Librarian"
            )
        )

        print("Admin account created successfully.")


# ---------------------------------------------------------
# DEMO DATA SEEDING
# ---------------------------------------------------------

def seed_initial_data(conn):
    """Synchronize admin credentials and insert demo data."""

    cursor = conn.cursor()

    # Always synchronize admin password
    sync_admin_account(cursor)

    # -----------------------------------------------------
    # SAMPLE BOOKS
    # -----------------------------------------------------

    book_count = cursor.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    if book_count == 0:

        sample_books = [
            ("Python Crash Course", "Eric Matthes", "9781593279288",
             "Computer Science", "No Starch Press", 2023, 6, 5),

            ("Clean Code", "Robert C. Martin", "9780132350884",
             "Software Engineering", "Prentice Hall", 2008, 4, 3),

            ("Introduction to Algorithms", "Thomas H. Cormen",
             "9780262046305", "Computer Science", "MIT Press",
             2022, 5, 4),

            ("Database System Concepts", "Abraham Silberschatz",
             "9780078022159", "Database", "McGraw-Hill",
             2019, 5, 5),

            ("Flask Web Development", "Miguel Grinberg",
             "9781491991732", "Web Development", "O'Reilly Media",
             2018, 3, 2),

            ("Higher Engineering Mathematics", "B.S. Grewal",
             "9788174091956", "Mathematics", "Khanna Publishers",
             2020, 7, 7),

            ("Operating System Concepts", "Abraham Silberschatz",
             "9781119800361", "Computer Science", "Wiley",
             2021, 4, 4),

            ("To Kill a Mockingbird", "Harper Lee", "9780061120084",
             "Literature", "Harper Perennial", 2006, 3, 3),
        ]

        cursor.executemany(
            """
            INSERT INTO books (
                title, author, isbn, category, publisher,
                publication_year, total_quantity, available_quantity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_books
        )

        print("Demo books inserted.")

    # -----------------------------------------------------
    # SAMPLE STUDENTS
    # -----------------------------------------------------

    student_count = cursor.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    if student_count == 0:

        today = date.today()

        sample_students = [
            ("Aarav Sharma", "CS2024001", "B.Tech CSE",
             "aarav.sharma@college.edu", "9876543210",
             (today - timedelta(days=45)).isoformat()),

            ("Priya Verma", "CS2024002", "B.Tech CSE",
             "priya.verma@college.edu", "9876543211",
             (today - timedelta(days=40)).isoformat()),

            ("Rohan Patel", "BC2024014", "BCA",
             "rohan.patel@college.edu", "9876543212",
             (today - timedelta(days=30)).isoformat()),

            ("Ananya Iyer", "IT2024008", "B.Sc IT",
             "ananya.iyer@college.edu", "9876543213",
             (today - timedelta(days=20)).isoformat()),

            ("Kabir Nair", "MC2024005", "MCA",
             "kabir.nair@college.edu", "9876543214",
             (today - timedelta(days=12)).isoformat()),

            ("Sneha Gupta", "EC2024019", "B.Tech ECE",
             "sneha.gupta@college.edu", "9876543215",
             (today - timedelta(days=5)).isoformat()),
        ]

        cursor.executemany(
            """
            INSERT INTO students (
                student_name, roll_number, course,
                email, phone, registration_date
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            sample_students
        )

        print("Demo students inserted.")

    # -----------------------------------------------------
    # SAMPLE ISSUE RECORDS
    # -----------------------------------------------------

    issue_count = cursor.execute(
        "SELECT COUNT(*) FROM issued_books"
    ).fetchone()[0]

    if issue_count == 0:

        today = date.today()

        sample_issues = [

            # Active, not overdue
            (
                1, 1,
                (today - timedelta(days=4)).isoformat(),
                (today + timedelta(days=10)).isoformat(),
                None, "Issued", 0.0
            ),

            # Active and overdue by 5 days
            (
                2, 2,
                (today - timedelta(days=19)).isoformat(),
                (today - timedelta(days=5)).isoformat(),
                None, "Issued", 0.0
            ),

            # Active, not overdue
            (
                3, 3,
                (today - timedelta(days=2)).isoformat(),
                (today + timedelta(days=12)).isoformat(),
                None, "Issued", 0.0
            ),

            # Active and overdue by 2 days
            (
                4, 5,
                (today - timedelta(days=16)).isoformat(),
                (today - timedelta(days=2)).isoformat(),
                None, "Issued", 0.0
            ),

            # Already returned on time
            (
                5, 4,
                (today - timedelta(days=20)).isoformat(),
                (today - timedelta(days=6)).isoformat(),
                (today - timedelta(days=8)).isoformat(),
                "Returned", 0.0
            ),

            # Already returned late
            (
                1, 6,
                (today - timedelta(days=28)).isoformat(),
                (today - timedelta(days=14)).isoformat(),
                (today - timedelta(days=11)).isoformat(),
                "Returned", 15.0
            ),
        ]

        cursor.executemany(
            """
            INSERT INTO issued_books (
                student_id, book_id, issue_date, due_date,
                return_date, status, fine_amount
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            sample_issues
        )

        print("Demo issue records inserted.")

    conn.commit()

    print("Database initialization completed successfully.")


# ---------------------------------------------------------
# DATABASE INITIALIZATION
# ---------------------------------------------------------

def init_db():
    """Create tables and initialize admin and demo records."""

    conn = get_db_connection()

    try:
        create_tables(conn)
        seed_initial_data(conn)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ---------------------------------------------------------
# DIRECT EXECUTION
# ---------------------------------------------------------

if __name__ == "__main__":

    init_db()

    print(
        f"Database initialized successfully at: {DATABASE_PATH}"
    )
