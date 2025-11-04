1. Schema Decisions: Natural vs surrogate keys? Why?
Used hybrid approach: Surrogate keys (SERIAL) for most tables for performance and flexibility.
Natural key only for trips table (trip_id) since it's already a meaningful unique identifier.
2. Constraints: What CHECK/UNIQUE constraints did you add?
CHECK constraints: Valid vehicle types, coordinate ranges, positive passengers/sequences.
UNIQUE constraints: No duplicate lines/stops, unique sequences per line, prevent duplicate events.
These ensure data integrity and prevent invalid data entry.
3. Complex Query: Which query was hardest? Why?
Q10 (Stops with above-average ridership) was most complex.
Required nested aggregation, CTEs, and multi-level grouping.
Demonstrates advanced SQL concepts.
4. Foreign Keys: Give example of invalid data they prevent
Adding trips to non-existent lines.
Recording events at non-existent stops.
Creating orphaned records when parent data is deleted.
5. When Relational: Why is SQL good for this domain?
Perfect fit for relational data (lines→stops→trips→events)
ACID properties ensure data consistency
Excellent for time-based queries and aggregations
Matches industry standards (GTFS)
Powerful analytics capabilities for ridership analysis