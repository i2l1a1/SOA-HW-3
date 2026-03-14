FROM python:3.12-slim

WORKDIR /app

COPY booking_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY flight_service.proto /app/
RUN pip install -q grpcio-tools && python -m grpc_tools.protoc -I/app -I. --python_out=/app --grpc_python_out=/app /app/flight_service.proto

COPY booking_service/app /app/app

ENV PYTHONPATH=/app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
