from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DB_PATH

# SQLite database connection
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


class DatasetRecord(Base):
    """
    Stores uploaded dataset information.
    """

    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)

    filename = Column(String, nullable=False)

    filepath = Column(String, nullable=False)

    uploaded_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    status = Column(
        String,
        default="UPLOADED"
    )


# Create tables if they do not exist
Base.metadata.create_all(bind=engine)


def get_db():
    """
    Creates a database session for each request.
    """

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()