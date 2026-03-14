import uuid
from datetime import datetime

import grpc
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel

from app.database import get_db, SessionLocal
from app.models import Booking
from app import grpc_client

app = FastAPI()


class CreateBookingBody(BaseModel):
    user_id: str
    flight_id: str
    passenger_name: str
    passenger_email: str
    seat_count: int


class CreateFlightBody(BaseModel):
    airline: str
    origin_airport: str
    destination_airport: str
    departure_time: str
    arrival_time: str
    price_cents: int
    total_seats: int


@app.get("/flights")
def list_flights(origin: str, destination: str, date: str | None = None):
    d = None
    if date:
        try:
            d = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format, use YYYY-MM-DD")
    try:
        flights = grpc_client.search_flights(origin, destination, d)
    except grpc.RpcError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return [grpc_client.flight_to_dict(f) for f in flights]


@app.post("/flights")
def create_flight(body: CreateFlightBody):
    try:
        dep = datetime.fromisoformat(body.departure_time)
        arr = datetime.fromisoformat(body.arrival_time)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid datetime format, use ISO 8601")
    try:
        f = grpc_client.create_flight(
            airline=body.airline,
            origin_airport=body.origin_airport,
            destination_airport=body.destination_airport,
            departure_time=dep,
            arrival_time=arr,
            price_cents=body.price_cents,
            total_seats=body.total_seats,
        )
    except grpc.RpcError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return grpc_client.flight_to_dict(f)


@app.get("/flights/{flight_id}")
def get_flight(flight_id: str):
    try:
        f = grpc_client.get_flight(flight_id)
    except grpc.RpcError as e:
        if e.code() == grpc.StatusCode.NOT_FOUND:
            raise HTTPException(status_code=404, detail="Flight not found")
        raise HTTPException(status_code=502, detail=str(e))
    return grpc_client.flight_to_dict(f)


@app.post("/bookings")
def create_booking(body: CreateBookingBody):
    booking_id = str(uuid.uuid4())
    try:
        flight = grpc_client.get_flight(body.flight_id)
    except grpc.RpcError as e:
        if e.code() == grpc.StatusCode.NOT_FOUND:
            raise HTTPException(status_code=400, detail="Flight not found")
        raise HTTPException(status_code=502, detail=str(e))
    try:
        res = grpc_client.reserve_seats(body.flight_id, body.seat_count, booking_id)
    except grpc.RpcError as e:
        if e.code() == grpc.StatusCode.RESOURCE_EXHAUSTED:
            raise HTTPException(status_code=400, detail="Not enough seats")
        if e.code() == grpc.StatusCode.NOT_FOUND:
            raise HTTPException(status_code=400, detail="Flight not found")
        raise HTTPException(status_code=502, detail=str(e))
    total_price = body.seat_count * flight.price_cents
    db = SessionLocal()
    try:
        booking = Booking(
            id=booking_id,
            user_id=body.user_id,
            flight_id=body.flight_id,
            seat_reservation_id=res.id,
            passenger_name=body.passenger_name,
            passenger_email=body.passenger_email,
            total_price=total_price,
            status="CONFIRMED",
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return {
            "id": booking.id,
            "user_id": booking.user_id,
            "flight_id": booking.flight_id,
            "seat_reservation_id": booking.seat_reservation_id,
            "passenger_name": booking.passenger_name,
            "passenger_email": booking.passenger_email,
            "total_price": booking.total_price,
            "status": booking.status,
        }
    except Exception:
        db.rollback()
        try:
            grpc_client.release_reservation(booking_id)
        except grpc.RpcError:
            pass
        booking = Booking(
            id=booking_id,
            user_id=body.user_id,
            flight_id=body.flight_id,
            seat_reservation_id=res.id,
            passenger_name=body.passenger_name,
            passenger_email=body.passenger_email,
            total_price=total_price,
            status="CANCELLED",
        )
        db.add(booking)
        db.commit()
        raise HTTPException(status_code=500, detail="Booking failed")
    finally:
        db.close()


@app.get("/bookings/{booking_id}")
def get_booking(booking_id: str):
    db = next(get_db())
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return {
        "id": booking.id,
        "user_id": booking.user_id,
        "flight_id": booking.flight_id,
        "seat_reservation_id": booking.seat_reservation_id,
        "passenger_name": booking.passenger_name,
        "passenger_email": booking.passenger_email,
        "total_price": booking.total_price,
        "status": booking.status,
    }


@app.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str):
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")
        if booking.status != "CONFIRMED":
            raise HTTPException(status_code=400, detail="Booking is not CONFIRMED")
        try:
            grpc_client.release_reservation(booking_id)
        except grpc.RpcError:
            pass
        booking.status = "CANCELLED"
        db.commit()
        return {"id": booking.id, "status": booking.status}
    finally:
        db.close()


@app.get("/bookings")
def list_bookings(user_id: str):
    db = next(get_db())
    bookings = db.query(Booking).filter(Booking.user_id == user_id).all()
    return [
        {
            "id": b.id,
            "user_id": b.user_id,
            "flight_id": b.flight_id,
            "seat_reservation_id": b.seat_reservation_id,
            "passenger_name": b.passenger_name,
            "passenger_email": b.passenger_email,
            "total_price": b.total_price,
            "status": b.status,
        }
        for b in bookings
    ]
