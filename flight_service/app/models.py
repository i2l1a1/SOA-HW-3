from datetime import datetime
from sqlalchemy import Column, String, Integer, BigInteger, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from .database import Base


class Flight(Base):
    __tablename__ = "flights"

    id = Column(String(36), primary_key=True)
    airline = Column(String(255), nullable=False)
    origin_airport = Column(String(10), nullable=False)
    destination_airport = Column(String(10), nullable=False)
    departure_time = Column(DateTime(timezone=True), nullable=False)
    arrival_time = Column(DateTime(timezone=True), nullable=False)
    price_cents = Column(BigInteger, nullable=False)
    status = Column(String(20), nullable=False, default="SCHEDULED")
    total_seats = Column(Integer, nullable=False)
    available_seats = Column(Integer, nullable=False)

    reservations = relationship("SeatReservation", back_populates="flight")


class SeatReservation(Base):
    __tablename__ = "seat_reservations"

    id = Column(String(36), primary_key=True)
    flight_id = Column(String(36), ForeignKey("flights.id"), nullable=False)
    booking_id = Column(String(36), nullable=False)
    seat_count = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="ACTIVE")

    flight = relationship("Flight", back_populates="reservations")
