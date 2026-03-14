ALTER TABLE bookings ADD CONSTRAINT chk_bookings_total_price CHECK (total_price > 0);
