## Запуск

```bash
docker-compose up --build
```

## Формат запросов

`POST /flights`
```bash
{
    "airline": "Aeroflot new 1",
    "origin_airport": "MSK",
    "destination_airport": "NY",
    "departure_time": "2026-05-01T10:00:00Z",
    "arrival_time": "2026-05-01T11:30:00Z",
    "price_cents": 5000000,
    "status": "SCHEDULED",
    "total_seats": 1000,
    "available_seats": 1000
}
```

`POST /bookings`
```bash
{
  "user_id": "u1",
  "flight_id": "6e6eceb9-f6e4-47d5-8263-e575fd84fcb4",
  "passenger_name": "Name...",
  "passenger_email": "name@gmail.com",
  "seat_count": 2
}
```



## Для генерации
`python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. flight_service.proto`