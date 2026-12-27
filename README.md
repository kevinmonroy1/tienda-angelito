# Tienda Angelito

A full-stack retail management system designed to simplify
the daily operations of small businesses.

Built with Python, Flask, and PostgreSQL, featuring a modern,
responsive interface with light and dark modes.

## Features

- Daily store opening and closing.
- Cash management and reconciliation.
- Point of sale (POS).
- Printable sales receipts.
- Product and category management.
- Inventory tracking and stock movement history.
- Supplier and purchase management.
- Weighted average inventory costing.
- Customer credit and payment tracking.
- Expense management.
- Internal product consumption tracking.
- Financial reports and business analytics.
- Excel and JSON data exports.
- User management and role-based access control.
- Audit logging.
- Responsive user interface.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Business logic |
| Flask | Backend framework |
| PostgreSQL | Relational database |
| SQLAlchemy | Object-relational mapping |
| Alembic | Database migrations |
| HTML5 | Interface structure |
| CSS3 | Styling and responsive design |
| JavaScript | Client-side functionality |
| Git | Version control |

## Project Architecture

The application follows a modular architecture that separates
business logic, database models, API routes, and presentation layers.

```text
tienda-angelito/
├── models/
├── routes/
├── services/
├── migrations/
├── static/
│   ├── css/
│   └── js/
├── templates/
├── tests/
├── app.py
├── config.py
├── commands.py
├── permissions.py
├── requirements.txt
└── .env.example
```

## Getting Started

### Prerequisites

- Python 3.13
- PostgreSQL
- Git

### Clone the repository

```bash
git clone https://github.com/kevinmonroy1/tienda-angelito.git
cd tienda-angelito
```

### Set up the environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Create a PostgreSQL database and configure the environment
variables with the appropriate database credentials and a
secure secret key.

### Apply database migrations

```bash
python -m flask --app app db upgrade
```

### Create an administrator account

```bash
python -m flask --app app crear-admin
```

### Run the application

```bash
python -m flask --app app run
```

Open the application in your browser:

http://127.0.0.1:5000/login

## Security

- Session-based authentication.
- Secure password hashing.
- CSRF protection.
- Role-based access control.
- Login rate limiting.
- Environment-based credential management.
- Server-side input validation.
- Database transactions.
- Audit logging.

## Data Privacy

This repository contains the application source code only.

Production databases, credentials, customer information,
and private business records are not included.

The live retail management system is not publicly accessible.

## Project Status

Functional application developed and manually tested in a
local environment. Production deployment and comprehensive
security testing have not been completed.

## Author

**Kevin Monroy**

- GitHub: [kevinmonroy1](https://github.com/kevinmonroy1)

---

Designed & Developed by Kevin Monroy 👾
