from sqlalchemy import Column, String, Integer, BigInteger

from .database import Base


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    flight_id = Column(String(36), nullable=False)
    seat_reservation_id = Column(String(36), nullable=False)
    passenger_name = Column(String(255), nullable=False)
    passenger_email = Column(String(255), nullable=False)
    total_price = Column(BigInteger, nullable=False)
    status = Column(String(20), nullable=False, default="CONFIRMED")
