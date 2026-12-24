# Expense Tracker Backend
FastAPI + SQLAlchemy. SQLite local, PostgreSQL via DATABASE_URL.
Run: pip install -r requirements.txt && uvicorn app.main:app --reload
Endpoints: /health, /auth/register, /auth/login, /transactions CRUD, /analytics/summary. Amounts in minor units (paise/cents).
