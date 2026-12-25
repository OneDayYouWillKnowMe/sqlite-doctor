"""Local, read-only diagnostics for SQLite databases."""
from .inspect import inspect_database

__version__ = "0.1.0"
__all__ = ["inspect_database", "__version__"]
