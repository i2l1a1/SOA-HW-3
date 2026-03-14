import uuid
from datetime import datetime

import grpc
import flight_service_pb2
import flight_service_pb2_grpc

from sqlalchemy import func
from app.cache import (
    get_flight as cache_get_flight,
    set_flight as cache_set_flight,
    get_search as cache_get_search,
    set_search as cache_set_search,
    invalidate_flight as cache_invalidate_flight,
    invalidate_search_keys as cache_invalidate_search,
)
from app.database import SessionLocal
from app.models import Flight, SeatReservation


def _dt_to_ts(dt):
    t = flight_service_pb2.Timestamp()
    t.seconds = int(dt.timestamp()) if dt else 0
    t.nanos = 0
    return t


def _ts_to_dt(ts):
    if not ts or not ts.seconds:
        return None
    return datetime.utcfromtimestamp(ts.seconds)


def _flight_to_proto(f):
    return flight_service_pb2.Flight(
        id=f.id,
        airline=f.airline,
        origin_airport=f.origin_airport,
        destination_airport=f.destination_airport,
        departure_time=_dt_to_ts(f.departure_time),
        arrival_time=_dt_to_ts(f.arrival_time),
        price_cents=f.price_cents,
        status=_flight_status_to_proto(f.status),
        total_seats=f.total_seats,
        available_seats=f.available_seats,
    )


def _flight_status_to_proto(s):
    return {
        "SCHEDULED": flight_service_pb2.FLIGHT_STATUS_SCHEDULED,
        "DEPARTED": flight_service_pb2.FLIGHT_STATUS_DEPARTED,
        "CANCELLED": flight_service_pb2.FLIGHT_STATUS_CANCELLED,
        "COMPLETED": flight_service_pb2.FLIGHT_STATUS_COMPLETED,
    }.get(s, flight_service_pb2.FLIGHT_STATUS_UNSPECIFIED)


def _reservation_to_proto(r):
    return flight_service_pb2.SeatReservation(
        id=r.id,
        flight_id=r.flight_id,
        booking_id=r.booking_id,
        seat_count=r.seat_count,
        status=_reservation_status_to_proto(r.status),
    )


def _reservation_status_to_proto(s):
    return {
        "ACTIVE": flight_service_pb2.SEAT_RESERVATION_STATUS_ACTIVE,
        "EXPIRED": flight_service_pb2.SEAT_RESERVATION_STATUS_EXPIRED,
        "RELEASED": flight_service_pb2.SEAT_RESERVATION_STATUS_RELEASED,
    }.get(s, flight_service_pb2.SEAT_RESERVATION_STATUS_UNSPECIFIED)


class FlightServicer(flight_service_pb2_grpc.FlightServiceServicer):
    def SearchFlights(self, request, context):
        origin = request.origin_airport or ""
        destination = request.destination_airport or ""
        date_str = (
            datetime.utcfromtimestamp(request.departure_date.seconds).strftime("%Y-%m-%d")
            if request.departure_date and request.departure_date.seconds
            else ""
        )
        cached = cache_get_search(origin, destination, date_str)
        if cached:
            return flight_service_pb2.SearchFlightsResponse.FromString(cached)
        db = SessionLocal()
        try:
            q = db.query(Flight).filter(Flight.status == "SCHEDULED")
            if request.origin_airport:
                q = q.filter(Flight.origin_airport == request.origin_airport)
            if request.destination_airport:
                q = q.filter(Flight.destination_airport == request.destination_airport)
            if request.departure_date and request.departure_date.seconds:
                d = datetime.utcfromtimestamp(request.departure_date.seconds).date()
                q = q.filter(func.date(Flight.departure_time) == d)
            flights = q.all()
            resp = flight_service_pb2.SearchFlightsResponse(
                flights=[_flight_to_proto(f) for f in flights]
            )
            cache_set_search(origin, destination, date_str, resp.SerializeToString())
            return resp
        finally:
            db.close()

    def GetFlight(self, request, context):
        cached = cache_get_flight(request.flight_id)
        if cached:
            return flight_service_pb2.GetFlightResponse.FromString(cached)
        db = SessionLocal()
        try:
            flight = db.query(Flight).filter(Flight.id == request.flight_id).first()
            if not flight:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Flight not found")
                return flight_service_pb2.GetFlightResponse()
            resp = flight_service_pb2.GetFlightResponse(flight=_flight_to_proto(flight))
            cache_set_flight(request.flight_id, resp.SerializeToString())
            return resp
        finally:
            db.close()

    def CreateFlight(self, request, context):
        db = SessionLocal()
        try:
            flight_id = str(uuid.uuid4())
            dep = _ts_to_dt(request.departure_time)
            arr = _ts_to_dt(request.arrival_time)
            flight = Flight(
                id=flight_id,
                airline=request.airline,
                origin_airport=request.origin_airport,
                destination_airport=request.destination_airport,
                departure_time=dep or datetime.utcnow(),
                arrival_time=arr or datetime.utcnow(),
                price_cents=request.price_cents,
                status="SCHEDULED",
                total_seats=request.total_seats,
                available_seats=request.total_seats,
            )
            db.add(flight)
            db.commit()
            db.refresh(flight)
            return flight_service_pb2.CreateFlightResponse(flight=_flight_to_proto(flight))
        except Exception as e:
            db.rollback()
            raise
        finally:
            db.close()

    def ReserveSeats(self, request, context):
        db = SessionLocal()
        try:
            existing = db.query(SeatReservation).filter(
                SeatReservation.booking_id == request.booking_id,
                SeatReservation.status == "ACTIVE",
            ).first()
            if existing:
                return flight_service_pb2.ReserveSeatsResponse(reservation=_reservation_to_proto(existing))
            flight = db.query(Flight).filter(Flight.id == request.flight_id).with_for_update().first()
            if not flight:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Flight not found")
                return flight_service_pb2.ReserveSeatsResponse()
            if flight.available_seats < request.seat_count:
                context.set_code(grpc.StatusCode.RESOURCE_EXHAUSTED)
                context.set_details("Not enough seats")
                return flight_service_pb2.ReserveSeatsResponse()
            flight.available_seats -= request.seat_count
            res = SeatReservation(
                id=str(uuid.uuid4()),
                flight_id=request.flight_id,
                booking_id=request.booking_id,
                seat_count=request.seat_count,
                status="ACTIVE",
            )
            db.add(res)
            db.commit()
            db.refresh(res)
            cache_invalidate_flight(request.flight_id)
            cache_invalidate_search()
            return flight_service_pb2.ReserveSeatsResponse(reservation=_reservation_to_proto(res))
        except Exception as e:
            db.rollback()
            raise
        finally:
            db.close()

    def ReleaseReservation(self, request, context):
        db = SessionLocal()
        try:
            res = db.query(SeatReservation).filter(
                SeatReservation.booking_id == request.booking_id,
                SeatReservation.status == "ACTIVE",
            ).first()
            if not res:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Reservation not found")
                return flight_service_pb2.ReleaseReservationResponse()
            flight = db.query(Flight).filter(Flight.id == res.flight_id).with_for_update().first()
            if flight:
                flight.available_seats += res.seat_count
            res.status = "RELEASED"
            db.commit()
            db.refresh(res)
            cache_invalidate_flight(res.flight_id)
            cache_invalidate_search()
            return flight_service_pb2.ReleaseReservationResponse(reservation=_reservation_to_proto(res))
        except Exception as e:
            db.rollback()
            raise
        finally:
            db.close()
