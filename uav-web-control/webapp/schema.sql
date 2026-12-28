BEGIN;
CREATE TABLE IF NOT EXISTS missions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
 altitude double precision NOT NULL CHECK(altitude BETWEEN 1 AND 10),
 hold_s double precision NOT NULL CHECK(hold_s BETWEEN 1 AND 120),
 revision integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS mission_name ON missions(lower(name));
CREATE TABLE IF NOT EXISTS waypoints (
 mission_id bigint REFERENCES missions ON DELETE CASCADE,
 ordinal integer CHECK(ordinal BETWEEN 1 AND 8),
 x double precision NOT NULL CHECK(x BETWEEN -10 AND 10),
 y double precision NOT NULL CHECK(y BETWEEN -10 AND 10),
 z double precision NOT NULL CHECK(z BETWEEN 1 AND 10),
 PRIMARY KEY(mission_id,ordinal)
);
CREATE TABLE IF NOT EXISTS flight_sessions (
 id text PRIMARY KEY, config jsonb NOT NULL, fingerprint text NOT NULL,
 imported_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS flight_results (
 session_id text PRIMARY KEY REFERENCES flight_sessions ON DELETE CASCADE,
 summary jsonb NOT NULL, performance jsonb,
 outcome text GENERATED ALWAYS AS (summary->>'outcome') STORED
);
CREATE TABLE IF NOT EXISTS telemetry (
 session_id text REFERENCES flight_sessions ON DELETE CASCADE,
 ordinal bigint, sample jsonb NOT NULL, PRIMARY KEY(session_id,ordinal)
);
CREATE TABLE IF NOT EXISTS flight_events (
 session_id text REFERENCES flight_sessions ON DELETE CASCADE,
 ordinal bigint, event jsonb NOT NULL, PRIMARY KEY(session_id,ordinal)
);
CREATE TABLE IF NOT EXISTS performance_metrics (
 session_id text REFERENCES flight_sessions ON DELETE CASCADE,
 ordinal bigint, sample jsonb NOT NULL, PRIMARY KEY(session_id,ordinal)
);
ALTER TABLE flight_sessions ADD COLUMN IF NOT EXISTS title text NOT NULL DEFAULT '';
ALTER TABLE flight_sessions ADD COLUMN IF NOT EXISTS note text NOT NULL DEFAULT '';
COMMIT;
