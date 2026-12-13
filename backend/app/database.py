from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import settings

url = settings.DATABASE_URL
connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
if url.startswith("mysql"):
    # Hosted MySQL (Aiven/TiDB/RDS...) requires SSL. `?ssl-mode=REQUIRED` is a common
    # URL convention but PyMySQL has no such kwarg -> strip it and pass ssl={} (default context).
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    if query.pop("ssl-mode", "").upper() == "REQUIRED" or query.pop("ssl", "") == "true":
        connect_args["ssl"] = {}
        url = urlunsplit(parts._replace(query=urlencode(query)))
engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
