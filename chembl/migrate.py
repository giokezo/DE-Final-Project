from __future__ import annotations

DEFAULT_MIGRATIONS_PATH = "migrations"


def apply_migrations(dsn: str, path: str = DEFAULT_MIGRATIONS_PATH) -> None:
    from yoyo import get_backend, read_migrations

    backend = get_backend(dsn)
    migrations = read_migrations(path)
    with backend.lock():
        backend.apply_migrations(backend.to_apply(migrations))
