# queries.py
import argparse, json, psycopg2
from datetime import time

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='localhost')
    p.add_argument('--port', type=int, default=5432)
    p.add_argument('--dbname', required=True)
    p.add_argument('--user', required=True)
    p.add_argument('--password', required=True)
    p.add_argument('--query', choices=[f'Q{i}' for i in range(1,11)])
    p.add_argument('--all', action='store_true')
    p.add_argument('--format', choices=['json','table'], default='json')
    p.add_argument('--param', nargs='*', help='可选参数，如线路名称/站名/Trip ID')
    return p.parse_args()

def connect(a):
    return psycopg2.connect(
        host=a.host, port=a.port, dbname=a.dbname, user=a.user, password=a.password
    )

def to_json(description, rows):
    cols = [d.name for d in description]
    results = [dict(zip(cols, r)) for r in rows]
    return {"description": description, "results": results, "count": len(results)}

def q1(cur, line_name='Route 20'):
    sql = """
    SELECT s.stop_name, ls.sequence, ls.time_offset
    FROM line_stops ls
    JOIN lines l  ON l.line_id = ls.line_id
    JOIN stops s  ON s.stop_id = ls.stop_id
    WHERE l.line_name = %s
    ORDER BY ls.sequence;
    """
    cur.execute(sql, (line_name,))
    return "Stops on line in order", cur.description, cur.fetchall()

def q2(cur):
    sql = """
    SELECT t.trip_id, l.line_name, t.scheduled_departure
    FROM trips t
    JOIN lines l ON l.line_id = t.line_id
    WHERE EXTRACT(HOUR FROM t.scheduled_departure) BETWEEN 7 AND 8
    ORDER BY t.scheduled_departure;
    """
    cur.execute(sql)
    return "Trips during 7-9am", cur.description, cur.fetchall()

def q3(cur):
    sql = """
    SELECT s.stop_name, COUNT(DISTINCT ls.line_id) AS line_count
    FROM line_stops ls
    JOIN stops s ON s.stop_id = ls.stop_id
    GROUP BY s.stop_id, s.stop_name
    HAVING COUNT(DISTINCT ls.line_id) >= 2
    ORDER BY line_count DESC, s.stop_name;
    """
    cur.execute(sql)
    return "Transfer stops", cur.description, cur.fetchall()

def q4(cur, trip_id='T0001'):
    sql = """
    SELECT s.stop_name, ls.sequence, ls.time_offset, se.scheduled, se.actual
    FROM trips t
    JOIN lines l  ON l.line_id = t.line_id
    JOIN line_stops ls ON ls.line_id = l.line_id
    JOIN stops s  ON s.stop_id = ls.stop_id
    LEFT JOIN stop_events se ON se.trip_pk = t.trip_pk AND se.stop_id = s.stop_id
    WHERE t.trip_id = %s
    ORDER BY ls.sequence;
    """
    cur.execute(sql, (trip_id,))
    return "Complete route for trip", cur.description, cur.fetchall()

def q5(cur, a='Wilshire / Veteran', b='Le Conte / Broxton'):
    sql = """
    SELECT DISTINCT l.line_name
    FROM line_stops lsa
    JOIN line_stops lsb ON lsa.line_id = lsb.line_id
    JOIN stops sa ON sa.stop_id = lsa.stop_id
    JOIN stops sb ON sb.stop_id = lsb.stop_id
    JOIN lines l ON l.line_id = lsa.line_id
    WHERE sa.stop_name = %s AND sb.stop_name = %s
    ORDER BY l.line_name;
    """
    cur.execute(sql, (a, b))
    return "Routes serving both stops", cur.description, cur.fetchall()

def q6(cur):
    sql = """
    SELECT l.line_name,
           AVG(x.total) AS avg_passengers
    FROM (
      SELECT t.line_id, (se.passengers_on + se.passengers_off) AS total
      FROM stop_events se
      JOIN trips t ON t.trip_pk = se.trip_pk
    ) x
    JOIN lines l ON l.line_id = x.line_id
    GROUP BY l.line_name
    ORDER BY avg_passengers DESC;
    """
    cur.execute(sql)
    return "Average ridership by line", cur.description, cur.fetchall()

def q7(cur):
    sql = """
    SELECT s.stop_name,
           SUM(se.passengers_on + se.passengers_off) AS total_activity
    FROM stop_events se
    JOIN stops s ON s.stop_id = se.stop_id
    GROUP BY s.stop_id, s.stop_name
    ORDER BY total_activity DESC
    LIMIT 10;
    """
    cur.execute(sql)
    return "Top 10 busiest stops", cur.description, cur.fetchall()

def q8(cur):
    sql = """
    SELECT l.line_name,
           COUNT(*) AS delay_count
    FROM stop_events se
    JOIN trips t ON t.trip_pk = se.trip_pk
    JOIN lines l ON l.line_id = t.line_id
    WHERE se.actual > se.scheduled + INTERVAL '2 minutes'
    GROUP BY l.line_name
    ORDER BY delay_count DESC;
    """
    cur.execute(sql)
    return "Delays by line (>2min late)", cur.description, cur.fetchall()

def q9(cur):
    sql = """
    SELECT t.trip_id,
           SUM(CASE WHEN se.actual > se.scheduled + INTERVAL '2 minutes' THEN 1 ELSE 0 END) AS delayed_stop_count
    FROM stop_events se
    JOIN trips t ON t.trip_pk = se.trip_pk
    GROUP BY t.trip_id
    HAVING SUM(CASE WHEN se.actual > se.scheduled + INTERVAL '2 minutes' THEN 1 ELSE 0 END) >= 3
    ORDER BY delayed_stop_count DESC, t.trip_id;
    """
    cur.execute(sql)
    return "Trips with 3+ delayed stops", cur.description, cur.fetchall()

def q10(cur):
    sql = """
    WITH totals AS (
      SELECT s.stop_id, s.stop_name, SUM(se.passengers_on) AS total_boardings
      FROM stop_events se
      JOIN stops s ON s.stop_id = se.stop_id
      GROUP BY s.stop_id, s.stop_name
    ), avg_all AS (
      SELECT AVG(total_boardings) AS avg_boardings FROM totals
    )
    SELECT t.stop_name, t.total_boardings
    FROM totals t CROSS JOIN avg_all a
    WHERE t.total_boardings > a.avg_boardings
    ORDER BY t.total_boardings DESC;
    """
    cur.execute(sql)
    return "Stops with above-average ridership", cur.description, cur.fetchall()

QUERY_MAP = {
    'Q1': q1, 'Q2': q2, 'Q3': q3, 'Q4': q4, 'Q5': q5,
    'Q6': q6, 'Q7': q7, 'Q8': q8, 'Q9': q9, 'Q10': q10
}

def main():
    a = parse_args()
    conn = connect(a)
    try:
        with conn.cursor() as cur:
            if a.all:
                for k in [f'Q{i}' for i in range(1,11)]:
                    title, desc, rows = QUERY_MAP[k](cur) if not a.param else QUERY_MAP[k](cur, *a.param)
                    out = {
                        "query": k,
                        "description": title,
                        "results": [dict(zip([d.name for d in desc], r)) for r in rows],
                        "count": len(rows)
                    }
                    print(json.dumps(out, default=str, ensure_ascii=False))
            else:
                title, desc, rows = QUERY_MAP[a.query](cur) if not a.param else QUERY_MAP[a.query](cur, *a.param)
                out = {
                    "query": a.query,
                    "description": title,
                    "results": [dict(zip([d.name for d in desc], r)) for r in rows],
                    "count": len(rows)
                }
                print(json.dumps(out, default=str, ensure_ascii=False))
    finally:
        conn.close()

if __name__ == "__main__":
    main()
