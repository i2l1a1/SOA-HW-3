import logging
import os
from concurrent import futures

import grpc
import flight_service_pb2_grpc
from app.auth_interceptor import AuthInterceptor
from app.grpc_servicer import FlightServicer


def run():
    logging.basicConfig(level=logging.INFO)
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=[AuthInterceptor()],
    )
    flight_service_pb2_grpc.add_FlightServiceServicer_to_server(FlightServicer(), server)
    port = os.environ.get("FLIGHT_GRPC_PORT", "50051")
    server.add_insecure_port(f"[::]:{port}")
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    run()
