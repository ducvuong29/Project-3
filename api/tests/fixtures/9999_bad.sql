-- Fixture only: must never live in api/db/migrations.
CREATE TABLE migrate_should_not_exist (id integer);
SELECT * FROM migration_table_that_does_not_exist;
