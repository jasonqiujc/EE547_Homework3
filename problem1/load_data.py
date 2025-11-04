# load_data.py
import argparse, csv, os, sys
import psycopg2
from psycopg2.extras import execute_values

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='localhost')
    p.add_argument('--port', type=int, default=5432)
    p.add_argument('--dbname', required=True)
    p.add_argument('--user', required=True)
    p.add_argument('--password', required=True)
    p.add_argument('--datadir', default='./data')
    p.add_argument('--schema', default='schema.sql')
    return p.parse_args()

def connect(a):
    return psycopg2.connect(
        host=a.host, port=a.port, dbname=a.dbname, user=a.user, password=a.password
    )

def run_sql(cur, path):
    with open(path, 'r', encoding='utf-8') as f:
        cur.execute(f.read())

def load_lines(cur, datadir):
    path = os.path.join(datadir, 'lines.csv')
    rows, values = [], []
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            values.append((row['line_name'], row['vehicle_type']))
    execute_values(cur,
        "INSERT INTO lines(line_name, vehicle_type) VALUES %s "
        "ON CONFLICT (line_name) DO NOTHING",
        values)
    cur.execute("SELECT COUNT(*) FROM lines")
    return path, cur.fetchone()[0]

def cache_map(cur, table, key_col, id_col):
    cur.execute(f"SELECT {id_col}, {key_col} FROM {table}")
    return {k: i for (i, k) in cur.fetchall()}

def load_stops(cur, datadir):
    path = os.path.join(datadir, 'stops.csv')
    values = []
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            values.append((row['stop_name'], float(row['latitude']), float(row['longitude'])))
    execute_values(cur,
        "INSERT INTO stops(stop_name, latitude, longitude) VALUES %s "
        "ON CONFLICT (stop_name) DO NOTHING",
        values)
    cur.execute("SELECT COUNT(*) FROM stops")
    return path, cur.fetchone()[0]

def load_line_stops(cur, datadir, line_map, stop_map):
    path = os.path.join(datadir, 'line_stops.csv')
    values = []
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            line_id = line_map[row['line_name']]
            stop_id = stop_map[row['stop_name']]
            values.append((line_id, stop_id, int(row['sequence']), int(row['time_offset'])))
    execute_values(cur,
        "INSERT INTO line_stops(line_id, stop_id, sequence, time_offset) VALUES %s "
        "ON CONFLICT DO NOTHING",
        values)
    cur.execute("SELECT COUNT(*) FROM line_stops")
    return path, cur.fetchone()[0]

def load_trips(cur, datadir, line_map):
    path = os.path.join(datadir, 'trips.csv')
    values = []
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            values.append((
                row['trip_id'],
                line_map[row['line_name']],
                row['scheduled_departure'],
                row['vehicle_id'],
            ))
    execute_values(cur,
        "INSERT INTO trips(trip_id, line_id, scheduled_departure, vehicle_id) VALUES %s "
        "ON CONFLICT (trip_id) DO NOTHING",
        values)
    # 建立 trip_id -> trip_pk 缓存
    cur.execute("SELECT trip_pk, trip_id FROM trips")
    trip_map = {tid: pk for pk, tid in cur.fetchall()}
    cur.execute("SELECT COUNT(*) FROM trips")
    return path, cur.fetchone()[0], trip_map

def load_stop_events(cur, datadir, trip_map, stop_map):
    path = os.path.join(datadir, 'stop_events.csv')
    values = []
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f)
        for row in r:
            values.append((
                trip_map[row['trip_id']],
                stop_map[row['stop_name']],
                row['scheduled'],
                row['actual'],
                int(row['passengers_on']),
                int(row['passengers_off']),
            ))
    chunk = 2000
    for i in range(0, len(values), chunk):
        execute_values(cur,
            "INSERT INTO stop_events(trip_pk, stop_id, scheduled, actual, passengers_on, passengers_off) VALUES %s "
            "ON CONFLICT DO NOTHING",
            values[i:i+chunk])
    cur.execute("SELECT COUNT(*) FROM stop_events")
    return path, cur.fetchone()[0]

def main():
    a = parse_args()
    conn = connect(a)
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            print(f"Connected to {a.dbname}@{a.host}")
            print("Creating schema...")
            run_sql(cur, a.schema)
            print("Tables created.")

            print("Loading lines...")
            _, _ = load_lines(cur, a.datadir)

            print("Loading stops...")
            _, _ = load_stops(cur, a.datadir)

            line_map = cache_map(cur, 'lines', 'line_name', 'line_id')
            stop_map = cache_map(cur, 'stops', 'stop_name', 'stop_id')

            print("Loading line_stops...")
            _, _ = load_line_stops(cur, a.datadir, line_map, stop_map)

            print("Loading trips...")
            _, _, trip_map = load_trips(cur, a.datadir, line_map)

            print("Loading stop_events...")
            _, total_events = load_stop_events(cur, a.datadir, trip_map, stop_map)

        conn.commit()
        print("Done.")
    except Exception as e:
        conn.rollback()
        print("Error:", e, file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()

if __name__ == "__main__":
    main()
