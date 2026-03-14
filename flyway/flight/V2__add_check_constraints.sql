ALTER TABLE flights ADD CONSTRAINT chk_flights_price_cents CHECK (price_cents > 0);
ALTER TABLE flights ADD CONSTRAINT chk_flights_total_seats CHECK (total_seats > 0);
ALTER TABLE flights ADD CONSTRAINT chk_flights_available_seats CHECK (available_seats >= 0);

ALTER TABLE seat_reservations ADD CONSTRAINT chk_seat_reservations_seat_count CHECK (seat_count > 0);
