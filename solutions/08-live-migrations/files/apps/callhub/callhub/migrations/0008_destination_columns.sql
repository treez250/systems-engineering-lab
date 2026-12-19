-- Module 08, step 1 of 5: EXPAND. Add the new columns, nullable, with no default.
-- Adding a nullable column is instant in SQLite (and in Postgres): no table rewrite.
-- Old code keeps working because it never mentions these columns.
ALTER TABLE call_sessions ADD COLUMN destination_type TEXT;
ALTER TABLE call_sessions ADD COLUMN destination_value TEXT;
