"""Test configuration that prevents API tests from touching a developer database.

The application builds its SQLAlchemy engine during import. Setting DATABASE_URL
before test modules import the app ensures that the module-level engine is SQLite,
not the developer's local PostgreSQL database. API integration tests then override
get_db with their own isolated in-memory SQLite database per test.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"
