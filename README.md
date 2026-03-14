# Flight Booking (gRPC + Redis)

## Запуск (п.3: PostgreSQL + оба сервиса)

Из корня проекта:

```bash
docker-compose up --build
```

- **Booking Service (REST)**: http://localhost:8000  
- **Flight Service (gRPC)**: localhost:50051  
- **Flight DB**: localhost:5433 — user `flight`, password `flight`, db `flight_db`  
- **Booking DB**: localhost:5434 — user `booking`, password `booking`, db `booking_db`

Миграции применяются через Flyway при старте (контейнеры flyway_flight и flyway_booking); затем запускаются сервисы.

### Примеры запросов к Booking Service

```bash
# Поиск рейсов (origin, destination обязательны; date опционален)
curl "http://localhost:8000/flights?origin=SVO&destination=LED&date=2026-04-01"

# Получение рейса
curl "http://localhost:8000/flights/{id}"

# Создание бронирования
curl -X POST "http://localhost:8000/bookings" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","flight_id":"...","passenger_name":"Ivan","passenger_email":"i@x.com","seat_count":2}'

# Список бронирований пользователя
curl "http://localhost:8000/bookings?user_id=u1"

# Отмена бронирования
curl -X POST "http://localhost:8000/bookings/{id}/cancel"
```

Перед тестами нужно добавить рейсы в БД Flight Service (например, через скрипт или отдельный админ-эндпоинт).

Для генерации: `python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. flight_service.proto`