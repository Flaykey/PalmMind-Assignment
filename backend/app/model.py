from sqlalchemy import Column,String,Integer,DateTime
from sqlalchemy.sql import func
from database import Base


class Document(Base):
    __tablename__ = "documents"

    document_id = Column(String,primary_key=True)
    filename = Column(String,nullable=False)
    file_extension = Column(String,nullable=False)
    total_chunks = Column(Integer,nullable=False)
    file_size = Column(Integer)
    chunk_size = Column(Integer,nullable=False)
    chunk_overlap = Column(Integer,nullable=False)
    chunking_strategy = Column(String,nullable=False)
    created_at = Column(DateTime(True),server_default=func.now())
    staus = Column(String,default="Completed")