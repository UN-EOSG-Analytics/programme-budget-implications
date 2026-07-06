-- Migration 001: Dedicated least-privilege database role for the Next.js app
--
-- The app (src/lib/db.ts) only needs to:
--   - read PBI data (pbis.pbis is written by the Python pipeline, not the app)
--   - read/write auth tables (users, magic_tokens)
--   - read the allowed_domains list
--
-- Run with the admin/owner connection, passing a password for the new role:
--   psql $DATABASE_URL -v pbis_app_password='<strong password>' -f sql/migrations/001_create_app_role.sql
--
-- Afterwards, point the app's DATABASE_URL at the new role:
--   postgresql://pbis_app:<password>@<host>:5432/<db>?sslmode=require

-- Create the role if it doesn't exist yet (idempotent)
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'pbis_app') THEN
    CREATE ROLE pbis_app LOGIN;
  END IF;
END $$;

-- Set/rotate the password (psql variable, see run command above)
ALTER ROLE pbis_app LOGIN PASSWORD :'pbis_app_password';

-- The app must be able to reach objects in the schema
GRANT USAGE ON SCHEMA pbis TO pbis_app;

-- PBI data: read-only (writes come from the Python pipeline under the admin role)
GRANT SELECT ON pbis.pbis TO pbis_app;

-- Auth: user profiles are created/updated on login and entity selection
GRANT SELECT, INSERT, UPDATE ON pbis.users TO pbis_app;

-- Magic tokens: created on login request, marked used on verification;
-- DELETE allows cleanup of expired tokens
GRANT SELECT, INSERT, UPDATE, DELETE ON pbis.magic_tokens TO pbis_app;

-- Domain allowlist: read-only reference data
GRANT SELECT ON pbis.allowed_domains TO pbis_app;
