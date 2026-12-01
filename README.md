# Library Management System

A beginner-friendly, modern web-based **Library Management System** built with **Python**, **Flask**, **SQLite**, **Bootstrap 5**, and **Font Awesome** as a six-week industrial training internship project.

---

## 1. Project Introduction

Managing books, student registrations, book issuing, returns, and overdue fines manually in registers is time-consuming and prone to human error. The **Library Management System** provides a clean, responsive web interface for a librarian to digitize and streamline daily library operations with accurate stock tracking and automated fine calculation.

---

## 2. Objectives

- Provide secure librarian login using hashed passwords and session protection.
- Maintain a searchable catalog of books with real-time total and available quantities.
- Manage student registrations and view active book loans per student.
- Automate the 14-day return due date when issuing books and prevent issuing out-of-stock books.
- Automate overdue day calculation and fine computation (`₹5` per overdue day) during book return.
- Generate printable library reports covering inventory, overdue books, student borrowing history, and transactions.
- Keep the codebase modular, well-commented, and easy to understand for an internship viva.

---

## 3. Technologies Used

| Layer | Technology |
| :--- | :--- |
| **Programming Language** | Python 3 |
| **Backend Framework** | Flask |
| **Database** | SQLite3 |
| **Password Hashing** | Werkzeug Security (`generate_password_hash`, `check_password_hash`) |
| **Frontend** | HTML5, CSS3, JavaScript |
| **UI Framework & Icons** | Bootstrap 5, Font Awesome 6, Chart.js |
| **Development IDE** | VS Code |

---

## 4. Features

- **Librarian Authentication**: Secure login/logout, session-protected dashboard routes, profile update, and password change.
- **Interactive Dashboard**: Summary cards (Total Books, Registered Students, Currently Issued, Available Books), category & circulation charts, recently issued books, and recent library activities.
- **Book Management**: Add, edit, delete, and search books by title, author, ISBN, or category. Automatically keeps `available_quantity` consistent with currently issued copies.
- **Student Management**: Register, update, delete, and search students by name, roll number, course, email, or phone. Prevents deleting students who still hold unreturned books.
- **Issue Book**: Select a registered student and an available book, choose the issue date, auto-calculate the 14-day due date, reduce available stock atomically, and block issuing books with 0 available copies.
- **Return Book**: View all currently issued books, preview live overdue days and fines (`₹5/day`), confirm return date, restore available stock, and record the final fine.
- **Printable Reports**: View inventory stats, overdue books list, student borrowing history, and filterable transaction logs with one-click print support.

---

## 5. Project Structure

```text
library_management_system/
│
├── app.py                  # Main Flask application with all routes and business logic
├── database.py             # SQLite connection, table schema creation, and sample data seeding
├── requirements.txt        # Python package dependencies
├── README.md               # Project documentation
│
├── database/
│   └── library.db          # SQLite database file (auto-created on startup)
│
├── templates/
│   ├── base.html           # Shared sidebar, top navbar, and layout template
│   ├── login.html          # Librarian login page
│   ├── dashboard.html      # Summary metrics, charts, and recent activity
│   ├── books.html          # View and search book catalog
│   ├── add_book.html       # Add and edit book form
│   ├── students.html       # View and search student records
│   ├── add_student.html    # Register and edit student form
│   ├── issue_book.html     # Issue book form with automatic 14-day due date
│   ├── return_book.html    # Return book list with overdue fine calculation
│   ├── reports.html        # Printable reports and borrowing history
│   └── profile.html        # Librarian profile and password management
│
└── static/
    ├── css/
    │   └── style.css       # Dark blue, white, and light grey theme + print styles
    ├── js/
    │   └── script.js       # Sidebar toggle, 14-day due date & fine preview logic
    └── images/
        └── library-logo.svg
```

---

## 6. Installation Instructions

1. **Navigate to the project folder:**
   ```bash
   cd library_management_system
   ```

2. **(Optional) Create and activate a virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate      # On macOS/Linux
   # venv\Scripts\activate       # On Windows
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## 7. How to Run the Project

1. **Run the Flask application:**
   ```bash
   python3 app.py
   ```
   *(The SQLite database `database/library.db` and starter sample data are created automatically on first run.)*

2. **Open your browser and visit:**
   ```text
   http://127.0.0.1:5000
   ```

---

## 8. Default Login Credentials

| Field | Value |
| :--- | :--- |
| **Username** | `admin` |
| **Password** | `admin123` |

*(You can change this password anytime from the **Profile** page after logging in.)*

---

## 9. Database Description

The application uses SQLite (`database/library.db`) with foreign keys enabled (`PRAGMA foreign_keys = ON;`) and four relational tables:

1. **`users`**
   - `id` (PK), `username` (UNIQUE), `password_hash`, `full_name`, `email`, `role`, `created_at`
   - Stores librarian login accounts with securely hashed passwords.

2. **`books`**
   - `book_id` (PK), `title`, `author`, `isbn` (UNIQUE), `category`, `publisher`, `publication_year`, `total_quantity`, `available_quantity`, `created_at`
   - Stores library book inventory with quantity constraints (`0 <= available_quantity <= total_quantity`).

3. **`students`**
   - `student_id` (PK), `student_name`, `roll_number` (UNIQUE), `course`, `email` (UNIQUE), `phone`, `registration_date`
   - Stores registered student borrower profiles.

4. **`issued_books`**
   - `issue_id` (PK), `student_id` (FK → `students.student_id`), `book_id` (FK → `books.book_id`), `issue_date`, `due_date`, `return_date`, `status` (`'Issued'` or `'Returned'`), `fine_amount`
   - Tracks all book issue and return transactions, connecting students and books.
