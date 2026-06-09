# HallPass Backend

Django REST API for smart hostel allocation and room booking at Caleb University.

## Setup

1. Copy `.env.example` to `.env`. The default database is **SQLite** (`db.sqlite3` in the project root).

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run migrations:

```bash
python manage.py migrate
```

4. Create an admin user:

```bash
python manage.py createsuperuser
```

5. Run the server:

```bash
python manage.py runserver
```

## API Documentation

- Swagger UI: http://127.0.0.1:8000/api/docs/
- ReDoc: http://127.0.0.1:8000/api/redoc/

## Management Commands

Expire stale hold sessions (run via cron every few minutes):

```bash
python manage.py expire_holds
```

## Production database (PostgreSQL)

When you deploy, set in `.env`:

```
DB_ENGINE=postgresql
DB_NAME=hallpass_db
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5432
```

Then run `python manage.py migrate`.

## Apps

- `accounts` — JWT auth, student/porter registration
- `hostels` — hostel, floor, room, bed management
- `bookings` — holds, Paystack payments, QR receipts
- `porter` — gate verification dashboard
