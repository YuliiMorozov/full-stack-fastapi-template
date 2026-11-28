from importlib import import_module
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.core.db import engine

migration = import_module(
    "app.alembic.versions.b7c2d4e8f1a3_replace_is_superuser_with_role"
)


def test_existing_users_keep_access_and_items() -> None:
    schema = f"roles_{uuid4().hex}"
    with engine.connect() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')
        connection.exec_driver_sql("""
            CREATE TABLE "user" (
                id integer PRIMARY KEY,
                is_superuser boolean NOT NULL,
                is_active boolean NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE item (owner_id integer REFERENCES "user" (id))
        """)
        connection.exec_driver_sql("""
            INSERT INTO "user" VALUES (1, true, true), (2, false, true), (3, true, false)
        """)
        connection.exec_driver_sql("INSERT INTO item VALUES (2)")
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert connection.exec_driver_sql(
                'SELECT id, role, is_active FROM "user" ORDER BY id'
            ).all() == [(1, "admin", True), (2, "member", True), (3, "admin", False)]
            assert (
                connection.exec_driver_sql("SELECT owner_id FROM item").scalar_one()
                == 2
            )
            connection.exec_driver_sql(
                """UPDATE "user" SET role = 'manager' WHERE id = 2"""
            )
            migration.downgrade()
            assert connection.exec_driver_sql(
                'SELECT id, is_superuser, is_active FROM "user" ORDER BY id'
            ).all() == [(1, True, True), (2, False, True), (3, True, False)]
