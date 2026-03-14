import os
import time
from datetime import datetime

import grpc
import flight_service_pb2
import flight_service_pb2_grpc

RETRY_CODES = (grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED)
BACKOFF_S = (0.1, 0.2, 0.4)


def _with_retry(fn):
    for attempt in range(3):
        try:
            return fn()
        except grpc.RpcError as e:
            if e.code() not in RETRY_CODES or attempt == 2:
                raise
            time.sleep(BACKOFF_S[attempt])


def to_proto_timestamp(dt=None):
    if dt is None:
        dt = datetime.utcnow()
    if not hasattr(dt, "hour"):
        from datetime import time
        dt = datetime.combine(dt, time(0, 0, 0))
    t = flight_service_pb2.Timestamp()
    t.seconds = int(dt.timestamp())
    t.nanos = 0
    return t


def _channel():
    host = os.environ.get("FLIGHT_GRPC_HOST", "localhost")
    port = os.environ.get("FLIGHT_GRPC_PORT", "50051")
    return grpc.insecure_channel(f"{host}:{port}")


def _metadata():
    key = os.environ.get("FLIGHT_GRPC_API_KEY", "")
    return [("x-api-key", key)] if key else []


def search_flights(origin: str, destination: str, date=None):
    req = flight_service_pb2.SearchFlightsRequest(
        origin_airport=origin,
        destination_airport=destination,
        departure_date=to_proto_timestamp(date) if date else None,
    )
    with _channel() as ch:
        stub = flight_service_pb2_grpc.FlightServiceStub(ch)
        resp = _with_retry(lambda: stub.SearchFlights(req, metadata=_metadata()))
    return resp.flights


def get_flight(flight_id: str):
    req = flight_service_pb2.GetFlightRequest(flight_id=flight_id)
    with _channel() as ch:
        stub = flight_service_pb2_grpc.FlightServiceStub(ch)
        resp = _with_retry(lambda: stub.GetFlight(req, metadata=_metadata()))
    return resp.flight


def create_flight(airline: str, origin_airport: str, destination_airport: str,
                  departure_time: datetime, arrival_time: datetime,
                  price_cents: int, total_seats: int):
    req = flight_service_pb2.CreateFlightRequest(
        airline=airline,
        origin_airport=origin_airport,
        destination_airport=destination_airport,
        departure_time=to_proto_timestamp(departure_time),
        arrival_time=to_proto_timestamp(arrival_time),
        price_cents=price_cents,
        total_seats=total_seats,
    )
    with _channel() as ch:
        stub = flight_service_pb2_grpc.FlightServiceStub(ch)
        resp = _with_retry(lambda: stub.CreateFlight(req, metadata=_metadata()))
    return resp.flight


def reserve_seats(flight_id: str, seat_count: int, booking_id: str):
    req = flight_service_pb2.ReserveSeatsRequest(
        flight_id=flight_id,
        seat_count=seat_count,
        booking_id=booking_id,
    )
    with _channel() as ch:
        stub = flight_service_pb2_grpc.FlightServiceStub(ch)
        resp = _with_retry(lambda: stub.ReserveSeats(req, metadata=_metadata()))
    return resp.reservation


def release_reservation(booking_id: str):
    req = flight_service_pb2.ReleaseReservationRequest(booking_id=booking_id)
    with _channel() as ch:
        stub = flight_service_pb2_grpc.FlightServiceStub(ch)
        resp = _with_retry(lambda: stub.ReleaseReservation(req, metadata=_metadata()))
    return resp.reservation


def flight_to_dict(f):
    return {
        "id": f.id,
        "airline": f.airline,
        "origin_airport": f.origin_airport,
        "destination_airport": f.destination_airport,
        "departure_time": datetime.utcfromtimestamp(f.departure_time.seconds).isoformat() + "Z" if f.departure_time.seconds else None,
        "arrival_time": datetime.utcfromtimestamp(f.arrival_time.seconds).isoformat() + "Z" if f.arrival_time.seconds else None,
        "price_cents": f.price_cents,
        "status": flight_status_str(f.status),
        "total_seats": f.total_seats,
        "available_seats": f.available_seats,
    }


def flight_status_str(s):
    return {
        flight_service_pb2.FLIGHT_STATUS_SCHEDULED: "SCHEDULED",
        flight_service_pb2.FLIGHT_STATUS_DEPARTED: "DEPARTED",
        flight_service_pb2.FLIGHT_STATUS_CANCELLED: "CANCELLED",
        flight_service_pb2.FLIGHT_STATUS_COMPLETED: "COMPLETED",
    }.get(s, "UNSPECIFIED")
