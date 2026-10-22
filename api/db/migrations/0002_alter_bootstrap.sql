-- Harmless alter proving ordered application after 0001.
ALTER TABLE schema_migrations
    ADD COLUMN IF NOT EXISTS applied_by text;
