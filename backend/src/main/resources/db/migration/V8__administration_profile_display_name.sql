-- ADM-003: optional name a user chooses for their own profile. NULL means not set.
ALTER TABLE app_user
    ADD COLUMN display_name varchar(80) CHECK (display_name IS NULL OR btrim(display_name) <> '');
