from sqlalchemy import Column,String,Integer,DateTime
from sqlalchemy.sql import func
from database import Base

#document table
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
    status = Column(String,default="Completed")


#booking table
class Bookings(Base):
    __tablename__ = "bookings"
    id = Column(Integer,primary_key=True,index=True)
    session_id = Column(String,nullable=False,index=True)
    name = Column(String,nullable=False)
    email = Column(String,nullable=False)
    date = Column(String,nullable=False) 
    time = Column(String,nullable=False)

