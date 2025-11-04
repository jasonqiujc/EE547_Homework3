-- Drop tables if they exist (for clean reloads)
DROP TABLE IF EXISTS stop_events CASCADE;
DROP TABLE IF EXISTS trips CASCADE;
DROP TABLE IF EXISTS line_stops CASCADE;
DROP TABLE IF EXISTS stops CASCADE;
DROP TABLE IF EXISTS lines CASCADE;

-- Table 1: Lines
CREATE TABLE lines (
    line_id SERIAL PRIMARY KEY,
    line_name VARCHAR(50) NOT NULL UNIQUE,
    vehicle_type VARCHAR(10) NOT NULL CHECK (vehicle_type IN ('rail', 'bus'))
);

-- Table 2: Stops
CREATE TABLE stops (
    stop_id SERIAL PRIMARY KEY,
    stop_name VARCHAR(100) NOT NULL UNIQUE,
    latitude DECIMAL(10, 6) NOT NULL CHECK (latitude >= -90 AND latitude <= 90),
    longitude DECIMAL(11, 6) NOT NULL CHECK (longitude >= -180 AND longitude <= 180)
);

-- Table 3: Line Stops (junction table with ordering)
CREATE TABLE line_stops (
    line_stop_id SERIAL PRIMARY KEY,
    line_id INTEGER NOT NULL REFERENCES lines(line_id) ON DELETE CASCADE,
    stop_id INTEGER NOT NULL REFERENCES stops(stop_id) ON DELETE CASCADE,
    sequence_number INTEGER NOT NULL CHECK (sequence_number > 0),
    time_offset_minutes INTEGER NOT NULL CHECK (time_offset_minutes >= 0),
    UNIQUE(line_id, stop_id, sequence_number),
    UNIQUE(line_id, sequence_number)
);

-- Table 4: Trips
CREATE TABLE trips (
    trip_id VARCHAR(20) PRIMARY KEY,
    line_id INTEGER NOT NULL REFERENCES lines(line_id) ON DELETE CASCADE,
    scheduled_departure TIMESTAMP NOT NULL,
    vehicle_id VARCHAR(20) NOT NULL
);

-- Table 5: Stop Events
CREATE TABLE stop_events (
    event_id SERIAL PRIMARY KEY,
    trip_id VARCHAR(20) NOT NULL REFERENCES trips(trip_id) ON DELETE CASCADE,
    stop_id INTEGER NOT NULL REFERENCES stops(stop_id) ON DELETE CASCADE,
    scheduled_time TIMESTAMP NOT NULL,
    actual_time TIMESTAMP NOT NULL,
    passengers_on INTEGER NOT NULL CHECK (passengers_on >= 0),
    passengers_off INTEGER NOT NULL CHECK (passengers_off >= 0),
    UNIQUE(trip_id, stop_id, scheduled_time)
);

-- Create indexes for better query performance
CREATE INDEX idx_line_stops_line ON line_stops(line_id);
CREATE INDEX idx_line_stops_stop ON line_stops(stop_id);
CREATE INDEX idx_trips_line ON trips(line_id);
CREATE INDEX idx_trips_departure ON trips(scheduled_departure);
CREATE INDEX idx_stop_events_trip ON stop_events(trip_id);
CREATE INDEX idx_stop_events_stop ON stop_events(stop_id);
CREATE INDEX idx_stop_events_times ON stop_events(scheduled_time, actual_time);
