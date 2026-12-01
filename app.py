"""
app.py
------
Main Flask application for the Library Management System.
Contains all routes for authentication, dashboard, book management,
student management, issuing/returning books, reports, and librarian profile.
"""

import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "library-management-secret-key-2026")

# Business rule constants
LOAN_DURATION_DAYS = 14
DAILY_FINE_INR = 5


# ---------------------------------------------------------------------------
# Helper Functions & Decorators
# ---------------------------------------------------------------------------

def login_required(view_func):
    """Protect routes so only authenticated librarians can access them."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the Library Management System.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    return wrapped_view


def parse_iso_date(date_str):
    """Parse a YYYY-MM-DD string into a date object, or return None if invalid."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def calculate_overdue_details(due_date_str, reference_date=None):
    """
    Calculate overdue days and fine (₹5 per overdue day) for a given due date.
    Returns a tuple: (overdue_days, fine_amount).
    """
    due_dt = parse_iso_date(due_date_str)
    if not due_dt:
        return 0, 0
    ref_dt = reference_date or date.today()
    overdue_days = max(0, (ref_dt - due_dt).days)
    fine_amount = overdue_days * DAILY_FINE_INR
    return overdue_days, fine_amount


def is_valid_email(email):
    """Basic validation for email format."""
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email or ""))


def is_valid_phone(phone):
    """Allow 7 to 15 digits (with optional leading + or spaces/hyphens)."""
    digits = re.sub(r"[\s\-\+\(\)]", "", phone or "")
    return digits.isdigit() and 7 <= len(digits) <= 15


@app.context_processor
def inject_global_template_vars():
    """Make common variables available in all templates automatically."""
    return {
        "today_iso": date.today().isoformat(),
        "default_due_iso": (date.today() + timedelta(days=LOAN_DURATION_DAYS)).isoformat(),
        "daily_fine": DAILY_FINE_INR,
        "loan_days": LOAN_DURATION_DAYS,
    }


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Redirect root URL to dashboard if logged in, otherwise to login page."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """Handle librarian login with hashed password verification."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter both username and password.", "danger")
            return render_template("login.html", username=username)

        conn = get_db_connection()
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
        finally:
            conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password. Please try again.", "danger")
        return render_template("login.html", username=username)

    return render_template("login.html", username="")


@app.route("/logout")
@login_required
def logout():
    """Clear the user session and redirect to the login page."""
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Display and update the logged-in librarian's profile and password."""
    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()

        if not user:
            session.clear()
            flash("User account not found. Please log in again.", "warning")
            return redirect(url_for("login"))

        if request.method == "POST":
            action = request.form.get("action", "update_profile")

            if action == "update_profile":
                full_name = request.form.get("full_name", "").strip()
                email = request.form.get("email", "").strip()

                if not full_name:
                    flash("Full name cannot be empty.", "danger")
                elif not is_valid_email(email):
                    flash("Please enter a valid email address.", "danger")
                else:
                    conn.execute(
                        "UPDATE users SET full_name = ?, email = ? WHERE id = ?",
                        (full_name, email, user["id"]),
                    )
                    conn.commit()
                    session["full_name"] = full_name
                    flash("Profile details updated successfully.", "success")
                    return redirect(url_for("profile"))

            elif action == "change_password":
                current_password = request.form.get("current_password", "")
                new_password = request.form.get("new_password", "")
                confirm_password = request.form.get("confirm_password", "")

                if not check_password_hash(user["password_hash"], current_password):
                    flash("Current password is incorrect.", "danger")
                elif len(new_password) < 6:
                    flash("New password must be at least 6 characters long.", "danger")
                elif new_password != confirm_password:
                    flash("New password and confirmation do not match.", "danger")
                else:
                    new_hash = generate_password_hash(new_password)
                    conn.execute(
                        "UPDATE users SET password_hash = ? WHERE id = ?",
                        (new_hash, user["id"]),
                    )
                    conn.commit()
                    flash("Password changed successfully.", "success")
                    return redirect(url_for("profile"))

        # Re-fetch updated user info
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        return render_template("profile.html", user=user)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dashboard Route
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    """Render the main dashboard with summary metrics, charts, and recent activity."""
    conn = get_db_connection()
    try:
        # Summary card metrics
        book_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_titles,
                COALESCE(SUM(total_quantity), 0) AS total_books,
                COALESCE(SUM(available_quantity), 0) AS available_books
            FROM books
            """
        ).fetchone()

        total_students = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        issued_count = conn.execute(
            "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued'"
        ).fetchone()[0]

        today_str = date.today().isoformat()
        overdue_count = conn.execute(
            "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued' AND due_date < ?",
            (today_str,),
        ).fetchone()[0]

        # Recently issued books (currently issued)
        recent_issued_rows = conn.execute(
            """
            SELECT
                ib.issue_id, ib.issue_date, ib.due_date, ib.status,
                s.student_name, s.roll_number,
                b.title AS book_title, b.author
            FROM issued_books ib
            JOIN students s ON ib.student_id = s.student_id
            JOIN books b ON ib.book_id = b.book_id
            WHERE ib.status = 'Issued'
            ORDER BY ib.issue_id DESC
            LIMIT 6
            """
        ).fetchall()

        recently_issued = []
        for row in recent_issued_rows:
            overdue_days, fine_amount = calculate_overdue_details(row["due_date"])
            item = dict(row)
            item["overdue_days"] = overdue_days
            item["estimated_fine"] = fine_amount
            recently_issued.append(item)

        # Recent library activities (both issued and returned)
        recent_activities = conn.execute(
            """
            SELECT
                ib.issue_id, ib.issue_date, ib.due_date, ib.return_date,
                ib.status, ib.fine_amount,
                s.student_name, s.roll_number,
                b.title AS book_title
            FROM issued_books ib
            JOIN students s ON ib.student_id = s.student_id
            JOIN books b ON ib.book_id = b.book_id
            ORDER BY ib.issue_id DESC
            LIMIT 8
            """
        ).fetchall()

        # Chart data: books grouped by category
        category_rows = conn.execute(
            """
            SELECT
                category,
                COALESCE(SUM(total_quantity), 0) AS total_qty,
                COALESCE(SUM(available_quantity), 0) AS available_qty
            FROM books
            GROUP BY category
            ORDER BY total_qty DESC
            """
        ).fetchall()

        category_labels = [row["category"] for row in category_rows]
        category_totals = [row["total_qty"] for row in category_rows]
        category_available = [row["available_qty"] for row in category_rows]

        return render_template(
            "dashboard.html",
            total_books=book_stats["total_books"],
            total_titles=book_stats["total_titles"],
            available_books=book_stats["available_books"],
            total_students=total_students,
            issued_books=issued_count,
            overdue_count=overdue_count,
            recently_issued=recently_issued,
            recent_activities=recent_activities,
            category_labels=category_labels,
            category_totals=category_totals,
            category_available=category_available,
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Book Management Routes
# ---------------------------------------------------------------------------

@app.route("/books")
@login_required
def books():
    """Display all books with search by title, author, or ISBN and category filter."""
    search_query = request.args.get("q", "").strip()
    category_filter = request.args.get("category", "").strip()

    conn = get_db_connection()
    try:
        categories = [
            row["category"]
            for row in conn.execute(
                "SELECT DISTINCT category FROM books ORDER BY category ASC"
            ).fetchall()
        ]

        sql = "SELECT * FROM books WHERE 1=1"
        params = []

        if search_query:
            like_pattern = f"%{search_query}%"
            sql += " AND (title LIKE ? OR author LIKE ? OR isbn LIKE ?)"
            params.extend([like_pattern, like_pattern, like_pattern])

        if category_filter:
            sql += " AND category = ?"
            params.append(category_filter)

        sql += " ORDER BY book_id DESC"
        book_list = conn.execute(sql, params).fetchall()

        return render_template(
            "books.html",
            books=book_list,
            categories=categories,
            search_query=search_query,
            category_filter=category_filter,
        )
    finally:
        conn.close()


def validate_book_form(form_data):
    """Validate add/edit book form inputs and return (cleaned_data, errors)."""
    errors = []
    title = form_data.get("title", "").strip()
    author = form_data.get("author", "").strip()
    isbn = form_data.get("isbn", "").strip()
    category = form_data.get("category", "").strip()
    publisher = form_data.get("publisher", "").strip()
    year_raw = form_data.get("publication_year", "").strip()
    qty_raw = form_data.get("total_quantity", "").strip()

    if not title:
        errors.append("Book title is required.")
    if not author:
        errors.append("Author name is required.")
    if not isbn or len(isbn) < 5:
        errors.append("Valid ISBN number is required (minimum 5 characters).")
    if not category:
        errors.append("Category is required.")
    if not publisher:
        errors.append("Publisher is required.")

    try:
        publication_year = int(year_raw)
        if publication_year < 1000 or publication_year > 2100:
            errors.append("Publication year must be between 1000 and 2100.")
    except ValueError:
        publication_year = None
        errors.append("Publication year must be a valid number.")

    try:
        total_quantity = int(qty_raw)
        if total_quantity < 1:
            errors.append("Total quantity must be at least 1.")
    except ValueError:
        total_quantity = None
        errors.append("Total quantity must be a valid whole number.")

    cleaned = {
        "title": title,
        "author": author,
        "isbn": isbn,
        "category": category,
        "publisher": publisher,
        "publication_year": publication_year,
        "total_quantity": total_quantity,
    }
    return cleaned, errors


@app.route("/books/add", methods=["GET", "POST"])
@login_required
def add_book():
    """Add a new book to the library catalog."""
    if request.method == "POST":
        cleaned, errors = validate_book_form(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("add_book.html", book=request.form, is_edit=False)

        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO books (
                    title, author, isbn, category, publisher,
                    publication_year, total_quantity, available_quantity
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cleaned["title"],
                    cleaned["author"],
                    cleaned["isbn"],
                    cleaned["category"],
                    cleaned["publisher"],
                    cleaned["publication_year"],
                    cleaned["total_quantity"],
                    cleaned["total_quantity"],  # All new copies start as available
                ),
            )
            conn.commit()
            flash(f"Book '{cleaned['title']}' added successfully!", "success")
            return redirect(url_for("books"))
        except sqlite3.IntegrityError:
            flash("A book with this ISBN number already exists.", "danger")
            return render_template("add_book.html", book=request.form, is_edit=False)
        finally:
            conn.close()

    return render_template("add_book.html", book=None, is_edit=False)


@app.route("/books/edit/<int:book_id>", methods=["GET", "POST"])
@login_required
def edit_book(book_id):
    """Edit an existing book's details while preserving issued copy consistency."""
    conn = get_db_connection()
    try:
        book = conn.execute(
            "SELECT * FROM books WHERE book_id = ?", (book_id,)
        ).fetchone()

        if not book:
            flash("Book not found.", "danger")
            return redirect(url_for("books"))

        currently_issued = book["total_quantity"] - book["available_quantity"]

        if request.method == "POST":
            cleaned, errors = validate_book_form(request.form)
            if cleaned["total_quantity"] is not None and cleaned["total_quantity"] < currently_issued:
                errors.append(
                    f"Total quantity cannot be less than currently issued copies ({currently_issued})."
                )

            if errors:
                for err in errors:
                    flash(err, "danger")
                form_book = dict(request.form)
                form_book["book_id"] = book_id
                form_book["available_quantity"] = book["available_quantity"]
                return render_template(
                    "add_book.html",
                    book=form_book,
                    is_edit=True,
                    currently_issued=currently_issued,
                )

            new_available = cleaned["total_quantity"] - currently_issued

            try:
                conn.execute(
                    """
                    UPDATE books
                    SET title = ?, author = ?, isbn = ?, category = ?,
                        publisher = ?, publication_year = ?,
                        total_quantity = ?, available_quantity = ?
                    WHERE book_id = ?
                    """,
                    (
                        cleaned["title"],
                        cleaned["author"],
                        cleaned["isbn"],
                        cleaned["category"],
                        cleaned["publisher"],
                        cleaned["publication_year"],
                        cleaned["total_quantity"],
                        new_available,
                        book_id,
                    ),
                )
                conn.commit()
                flash(f"Book '{cleaned['title']}' updated successfully!", "success")
                return redirect(url_for("books"))
            except sqlite3.IntegrityError:
                flash("Another book already uses this ISBN number.", "danger")
                form_book = dict(request.form)
                form_book["book_id"] = book_id
                form_book["available_quantity"] = book["available_quantity"]
                return render_template(
                    "add_book.html",
                    book=form_book,
                    is_edit=True,
                    currently_issued=currently_issued,
                )

        return render_template(
            "add_book.html",
            book=book,
            is_edit=True,
            currently_issued=currently_issued,
        )
    finally:
        conn.close()


@app.route("/books/delete/<int:book_id>", methods=["POST"])
@login_required
def delete_book(book_id):
    """Delete a book only if none of its copies are currently issued."""
    conn = get_db_connection()
    try:
        book = conn.execute(
            "SELECT * FROM books WHERE book_id = ?", (book_id,)
        ).fetchone()

        if not book:
            flash("Book not found.", "danger")
            return redirect(url_for("books"))

        active_issues = conn.execute(
            "SELECT COUNT(*) FROM issued_books WHERE book_id = ? AND status = 'Issued'",
            (book_id,),
        ).fetchone()[0]

        if active_issues > 0:
            flash(
                f"Cannot delete '{book['title']}' because {active_issues} copy/copies are currently issued.",
                "danger",
            )
            return redirect(url_for("books"))

        conn.execute("DELETE FROM books WHERE book_id = ?", (book_id,))
        conn.commit()
        flash(f"Book '{book['title']}' deleted successfully.", "success")
        return redirect(url_for("books"))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Student Management Routes
# ---------------------------------------------------------------------------

@app.route("/students")
@login_required
def students():
    """Display all registered students with search functionality."""
    search_query = request.args.get("q", "").strip()

    conn = get_db_connection()
    try:
        sql = """
            SELECT
                s.*,
                (
                    SELECT COUNT(*)
                    FROM issued_books ib
                    WHERE ib.student_id = s.student_id AND ib.status = 'Issued'
                ) AS active_books_count
            FROM students s
            WHERE 1=1
        """
        params = []

        if search_query:
            like_pattern = f"%{search_query}%"
            sql += """
                AND (
                    s.student_name LIKE ?
                    OR s.roll_number LIKE ?
                    OR s.course LIKE ?
                    OR s.email LIKE ?
                    OR s.phone LIKE ?
                )
            """
            params.extend([like_pattern] * 5)

        sql += " ORDER BY s.student_id DESC"
        student_list = conn.execute(sql, params).fetchall()

        return render_template(
            "students.html",
            students=student_list,
            search_query=search_query,
        )
    finally:
        conn.close()


def validate_student_form(form_data):
    """Validate add/edit student form inputs and return (cleaned_data, errors)."""
    errors = []
    student_name = form_data.get("student_name", "").strip()
    roll_number = form_data.get("roll_number", "").strip().upper()
    course = form_data.get("course", "").strip()
    email = form_data.get("email", "").strip().lower()
    phone = form_data.get("phone", "").strip()
    registration_date = form_data.get("registration_date", "").strip() or date.today().isoformat()

    if not student_name:
        errors.append("Student name is required.")
    if not roll_number:
        errors.append("Roll number is required.")
    if not course:
        errors.append("Course is required.")
    if not is_valid_email(email):
        errors.append("Please enter a valid email address.")
    if not is_valid_phone(phone):
        errors.append("Please enter a valid phone number (7 to 15 digits).")
    if not parse_iso_date(registration_date):
        errors.append("Please enter a valid registration date.")

    cleaned = {
        "student_name": student_name,
        "roll_number": roll_number,
        "course": course,
        "email": email,
        "phone": phone,
        "registration_date": registration_date,
    }
    return cleaned, errors


@app.route("/students/add", methods=["GET", "POST"])
@login_required
def add_student():
    """Register a new student."""
    if request.method == "POST":
        cleaned, errors = validate_student_form(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("add_student.html", student=request.form, is_edit=False)

        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO students (
                    student_name, roll_number, course, email, phone, registration_date
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    cleaned["student_name"],
                    cleaned["roll_number"],
                    cleaned["course"],
                    cleaned["email"],
                    cleaned["phone"],
                    cleaned["registration_date"],
                ),
            )
            conn.commit()
            flash(f"Student '{cleaned['student_name']}' registered successfully!", "success")
            return redirect(url_for("students"))
        except sqlite3.IntegrityError:
            flash("A student with this Roll Number or Email already exists.", "danger")
            return render_template("add_student.html", student=request.form, is_edit=False)
        finally:
            conn.close()

    return render_template("add_student.html", student=None, is_edit=False)


@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
@login_required
def edit_student(student_id):
    """Update an existing student's details."""
    conn = get_db_connection()
    try:
        student = conn.execute(
            "SELECT * FROM students WHERE student_id = ?", (student_id,)
        ).fetchone()

        if not student:
            flash("Student record not found.", "danger")
            return redirect(url_for("students"))

        if request.method == "POST":
            cleaned, errors = validate_student_form(request.form)
            if errors:
                for err in errors:
                    flash(err, "danger")
                form_student = dict(request.form)
                form_student["student_id"] = student_id
                return render_template("add_student.html", student=form_student, is_edit=True)

            try:
                conn.execute(
                    """
                    UPDATE students
                    SET student_name = ?, roll_number = ?, course = ?,
                        email = ?, phone = ?, registration_date = ?
                    WHERE student_id = ?
                    """,
                    (
                        cleaned["student_name"],
                        cleaned["roll_number"],
                        cleaned["course"],
                        cleaned["email"],
                        cleaned["phone"],
                        cleaned["registration_date"],
                        student_id,
                    ),
                )
                conn.commit()
                flash(f"Student '{cleaned['student_name']}' updated successfully!", "success")
                return redirect(url_for("students"))
            except sqlite3.IntegrityError:
                flash("Another student already uses this Roll Number or Email.", "danger")
                form_student = dict(request.form)
                form_student["student_id"] = student_id
                return render_template("add_student.html", student=form_student, is_edit=True)

        return render_template("add_student.html", student=student, is_edit=True)
    finally:
        conn.close()


@app.route("/students/delete/<int:student_id>", methods=["POST"])
@login_required
def delete_student(student_id):
    """Delete a student record if they have no currently unreturned books."""
    conn = get_db_connection()
    try:
        student = conn.execute(
            "SELECT * FROM students WHERE student_id = ?", (student_id,)
        ).fetchone()

        if not student:
            flash("Student record not found.", "danger")
            return redirect(url_for("students"))

        active_issues = conn.execute(
            "SELECT COUNT(*) FROM issued_books WHERE student_id = ? AND status = 'Issued'",
            (student_id,),
        ).fetchone()[0]

        if active_issues > 0:
            flash(
                f"Cannot delete '{student['student_name']}' because they currently have {active_issues} unreturned book(s).",
                "danger",
            )
            return redirect(url_for("students"))

        conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
        conn.commit()
        flash(f"Student '{student['student_name']}' deleted successfully.", "success")
        return redirect(url_for("students"))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Issue & Return Book Routes
# ---------------------------------------------------------------------------

@app.route("/issue", methods=["GET", "POST"])
@login_required
def issue_book():
    """Issue an available book to a registered student with automatic 14-day due date."""
    conn = get_db_connection()
    try:
        if request.method == "POST":
            student_id_raw = request.form.get("student_id", "").strip()
            book_id_raw = request.form.get("book_id", "").strip()
            issue_date_str = request.form.get("issue_date", "").strip()

            issue_dt = parse_iso_date(issue_date_str)
            if not student_id_raw or not book_id_raw:
                flash("Please select both a student and a book.", "danger")
                return redirect(url_for("issue_book"))

            if not issue_dt:
                flash("Please provide a valid issue date.", "danger")
                return redirect(url_for("issue_book"))

            try:
                student_id = int(student_id_raw)
                book_id = int(book_id_raw)
            except ValueError:
                flash("Invalid student or book selection.", "danger")
                return redirect(url_for("issue_book"))

            student = conn.execute(
                "SELECT * FROM students WHERE student_id = ?", (student_id,)
            ).fetchone()
            book = conn.execute(
                "SELECT * FROM books WHERE book_id = ?", (book_id,)
            ).fetchone()

            if not student:
                flash("Selected student does not exist.", "danger")
                return redirect(url_for("issue_book"))

            if not book:
                flash("Selected book does not exist.", "danger")
                return redirect(url_for("issue_book"))

            if book["available_quantity"] <= 0:
                flash(
                    f"Cannot issue '{book['title']}' — no copies are currently available.",
                    "danger",
                )
                return redirect(url_for("issue_book"))

            due_dt = issue_dt + timedelta(days=LOAN_DURATION_DAYS)

            # Perform atomic insert + stock decrement
            conn.execute(
                """
                INSERT INTO issued_books (
                    student_id, book_id, issue_date, due_date, status, fine_amount
                )
                VALUES (?, ?, ?, ?, 'Issued', 0.0)
                """,
                (student_id, book_id, issue_dt.isoformat(), due_dt.isoformat()),
            )
            conn.execute(
                """
                UPDATE books
                SET available_quantity = available_quantity - 1
                WHERE book_id = ? AND available_quantity > 0
                """,
                (book_id,),
            )
            conn.commit()

            flash(
                f"Issued '{book['title']}' to {student['student_name']}. Due date: {due_dt.isoformat()}.",
                "success",
            )
            return redirect(url_for("issue_book"))

        students_list = conn.execute(
            "SELECT * FROM students ORDER BY student_name ASC"
        ).fetchall()
        available_books = conn.execute(
            "SELECT * FROM books WHERE available_quantity > 0 ORDER BY title ASC"
        ).fetchall()
        unavailable_books = conn.execute(
            "SELECT * FROM books WHERE available_quantity = 0 ORDER BY title ASC"
        ).fetchall()

        return render_template(
            "issue_book.html",
            students=students_list,
            available_books=available_books,
            unavailable_books=unavailable_books,
        )
    finally:
        conn.close()


@app.route("/return")
@login_required
def return_book_list():
    """Display all currently issued books with live overdue days and fine estimates."""
    search_query = request.args.get("q", "").strip()

    conn = get_db_connection()
    try:
        sql = """
            SELECT
                ib.issue_id, ib.issue_date, ib.due_date, ib.status,
                s.student_id, s.student_name, s.roll_number, s.course,
                b.book_id, b.title AS book_title, b.author, b.isbn
            FROM issued_books ib
            JOIN students s ON ib.student_id = s.student_id
            JOIN books b ON ib.book_id = b.book_id
            WHERE ib.status = 'Issued'
        """
        params = []

        if search_query:
            like_pattern = f"%{search_query}%"
            sql += """
                AND (
                    s.student_name LIKE ?
                    OR s.roll_number LIKE ?
                    OR b.title LIKE ?
                    OR b.isbn LIKE ?
                )
            """
            params.extend([like_pattern] * 4)

        sql += " ORDER BY ib.due_date ASC"
        rows = conn.execute(sql, params).fetchall()

        issued_records = []
        total_estimated_fines = 0
        overdue_total = 0

        for row in rows:
            overdue_days, fine_amount = calculate_overdue_details(row["due_date"])
            if overdue_days > 0:
                overdue_total += 1
                total_estimated_fines += fine_amount
            item = dict(row)
            item["overdue_days"] = overdue_days
            item["estimated_fine"] = fine_amount
            issued_records.append(item)

        return render_template(
            "return_book.html",
            issued_records=issued_records,
            search_query=search_query,
            overdue_total=overdue_total,
            total_estimated_fines=total_estimated_fines,
        )
    finally:
        conn.close()


@app.route("/return/<int:issue_id>", methods=["POST"])
@login_required
def process_return_book(issue_id):
    """Process returning an issued book, calculating overdue fine and restoring stock."""
    return_date_raw = request.form.get("return_date", "").strip()
    return_dt = parse_iso_date(return_date_raw) if return_date_raw else date.today()

    if not return_dt:
        flash("Invalid return date provided.", "danger")
        return redirect(url_for("return_book_list"))

    conn = get_db_connection()
    try:
        issue_record = conn.execute(
            """
            SELECT ib.*, b.title AS book_title, b.available_quantity, b.total_quantity,
                   s.student_name
            FROM issued_books ib
            JOIN books b ON ib.book_id = b.book_id
            JOIN students s ON ib.student_id = s.student_id
            WHERE ib.issue_id = ?
            """,
            (issue_id,),
        ).fetchone()

        if not issue_record:
            flash("Issue record not found.", "danger")
            return redirect(url_for("return_book_list"))

        if issue_record["status"] == "Returned":
            flash("This book has already been returned.", "warning")
            return redirect(url_for("return_book_list"))

        issue_dt = parse_iso_date(issue_record["issue_date"])
        if issue_dt and return_dt < issue_dt:
            flash("Return date cannot be earlier than the issue date.", "danger")
            return redirect(url_for("return_book_list"))

        overdue_days, fine_amount = calculate_overdue_details(
            issue_record["due_date"], reference_date=return_dt
        )

        # Update issued_books and increment book's available_quantity atomically
        conn.execute(
            """
            UPDATE issued_books
            SET return_date = ?, status = 'Returned', fine_amount = ?
            WHERE issue_id = ?
            """,
            (return_dt.isoformat(), float(fine_amount), issue_id),
        )
        conn.execute(
            """
            UPDATE books
            SET available_quantity = MIN(total_quantity, available_quantity + 1)
            WHERE book_id = ?
            """,
            (issue_record["book_id"],),
        )
        conn.commit()

        if overdue_days > 0:
            flash(
                f"Returned '{issue_record['book_title']}' from {issue_record['student_name']}. "
                f"Overdue by {overdue_days} day(s) — Fine: ₹{fine_amount}.",
                "warning",
            )
        else:
            flash(
                f"Returned '{issue_record['book_title']}' from {issue_record['student_name']} on time. No fine.",
                "success",
            )

        return redirect(url_for("return_book_list"))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Reports Route
# ---------------------------------------------------------------------------

@app.route("/reports")
@login_required
def reports():
    """Generate comprehensive printable library reports."""
    status_filter = request.args.get("status", "all").strip().lower()
    student_filter = request.args.get("student_id", "").strip()

    conn = get_db_connection()
    try:
        today_str = date.today().isoformat()

        # Core inventory stats
        book_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_titles,
                COALESCE(SUM(total_quantity), 0) AS total_books,
                COALESCE(SUM(available_quantity), 0) AS available_books
            FROM books
            """
        ).fetchone()

        issued_count = conn.execute(
            "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued'"
        ).fetchone()[0]

        collected_fines = conn.execute(
            "SELECT COALESCE(SUM(fine_amount), 0) FROM issued_books WHERE status = 'Returned'"
        ).fetchone()[0]

        # Overdue books list
        overdue_rows = conn.execute(
            """
            SELECT
                ib.issue_id, ib.issue_date, ib.due_date,
                s.student_name, s.roll_number, s.course, s.phone,
                b.title AS book_title, b.isbn
            FROM issued_books ib
            JOIN students s ON ib.student_id = s.student_id
            JOIN books b ON ib.book_id = b.book_id
            WHERE ib.status = 'Issued' AND ib.due_date < ?
            ORDER BY ib.due_date ASC
            """,
            (today_str,),
        ).fetchall()

        overdue_books = []
        pending_fines = 0
        for row in overdue_rows:
            overdue_days, fine_amount = calculate_overdue_details(row["due_date"])
            pending_fines += fine_amount
            item = dict(row)
            item["overdue_days"] = overdue_days
            item["estimated_fine"] = fine_amount
            overdue_books.append(item)

        # Student borrowing summary
        student_history = conn.execute(
            """
            SELECT
                s.student_id, s.student_name, s.roll_number, s.course,
                COUNT(ib.issue_id) AS total_borrowed,
                SUM(CASE WHEN ib.status = 'Issued' THEN 1 ELSE 0 END) AS currently_issued,
                SUM(CASE WHEN ib.status = 'Returned' THEN 1 ELSE 0 END) AS total_returned,
                COALESCE(SUM(ib.fine_amount), 0) AS total_fine_paid
            FROM students s
            LEFT JOIN issued_books ib ON s.student_id = ib.student_id
            GROUP BY s.student_id
            ORDER BY total_borrowed DESC, s.student_name ASC
            """
        ).fetchall()

        # Recent / filtered transactions
        tx_sql = """
            SELECT
                ib.*, s.student_name, s.roll_number, b.title AS book_title, b.isbn
            FROM issued_books ib
            JOIN students s ON ib.student_id = s.student_id
            JOIN books b ON ib.book_id = b.book_id
            WHERE 1=1
        """
        tx_params = []

        if status_filter == "issued":
            tx_sql += " AND ib.status = 'Issued'"
        elif status_filter == "returned":
            tx_sql += " AND ib.status = 'Returned'"
        elif status_filter == "overdue":
            tx_sql += " AND ib.status = 'Issued' AND ib.due_date < ?"
            tx_params.append(today_str)

        if student_filter.isdigit():
            tx_sql += " AND s.student_id = ?"
            tx_params.append(int(student_filter))

        tx_sql += " ORDER BY ib.issue_id DESC"
        tx_rows = conn.execute(tx_sql, tx_params).fetchall()

        transactions = []
        for row in tx_rows:
            item = dict(row)
            if item["status"] == "Issued":
                overdue_days, est_fine = calculate_overdue_details(item["due_date"])
                item["overdue_days"] = overdue_days
                item["display_fine"] = est_fine
                item["is_overdue"] = overdue_days > 0
            else:
                item["overdue_days"] = 0
                item["display_fine"] = int(item["fine_amount"])
                item["is_overdue"] = False
            transactions.append(item)

        students_dropdown = conn.execute(
            "SELECT student_id, student_name, roll_number FROM students ORDER BY student_name ASC"
        ).fetchall()

        return render_template(
            "reports.html",
            total_books=book_stats["total_books"],
            total_titles=book_stats["total_titles"],
            available_books=book_stats["available_books"],
            issued_books=issued_count,
            overdue_count=len(overdue_books),
            overdue_books=overdue_books,
            collected_fines=int(collected_fines),
            pending_fines=pending_fines,
            student_history=student_history,
            transactions=transactions,
            students_dropdown=students_dropdown,
            status_filter=status_filter,
            student_filter=student_filter,
            generated_on=datetime.now().strftime("%d %b %Y, %I:%M %p"),
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Error Handlers & App Entry Point
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def page_not_found(error):
    """Handle missing pages gracefully."""
    flash("The requested page was not found.", "warning")
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.errorhandler(500)
def internal_server_error(error):
    """Handle unexpected server errors gracefully."""
    flash("An unexpected error occurred. Please try again.", "danger")
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# Ensure database tables and seed data exist whenever the app starts
init_db()
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
