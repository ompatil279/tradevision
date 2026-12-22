import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/test")
os.environ.setdefault("REDIS_URL", "redis://localhost")
