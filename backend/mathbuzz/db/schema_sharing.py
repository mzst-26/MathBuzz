#migration of the v4 sharing area, course ids, import records, export records and imported source references
sharingMigration = """
    CREATE TABLE course_ids (
        space_id TEXT PRIMARY KEY REFERENCES spaces(id) ON DELETE CASCADE,
        course_id TEXT NOT NULL,
        origin_course_id TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL
    );
    CREATE INDEX course_ids_course ON course_ids(course_id);
    CREATE TABLE course_imports (
        id TEXT PRIMARY KEY,
        space_id TEXT REFERENCES spaces(id) ON DELETE SET NULL,
        course_id TEXT NOT NULL,
        title TEXT NOT NULL,
        mode TEXT NOT NULL,
        replaced_space_id TEXT NOT NULL DEFAULT '',
        fingerprint TEXT NOT NULL,
        package_version INTEGER NOT NULL,
        schema_version INTEGER NOT NULL,
        upgraded_from INTEGER,
        units INTEGER NOT NULL DEFAULT 0,
        files INTEGER NOT NULL DEFAULT 0,
        imported_at REAL NOT NULL
    );
    CREATE INDEX course_imports_space ON course_imports(space_id, imported_at);
    CREATE TABLE course_exports (
        id TEXT PRIMARY KEY,
        space_id TEXT REFERENCES spaces(id) ON DELETE SET NULL,
        course_id TEXT NOT NULL,
        fingerprint TEXT NOT NULL,
        size INTEGER NOT NULL,
        exported_at REAL NOT NULL
    );
    CREATE INDEX course_exports_space ON course_exports(space_id, exported_at);
    CREATE TABLE course_sources (
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        source_id TEXT NOT NULL,
        title TEXT NOT NULL DEFAULT '',
        filename TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT '',
        pages INTEGER NOT NULL DEFAULT 0,
        refs_json TEXT NOT NULL DEFAULT '[]',
        PRIMARY KEY (space_id, source_id)
    );
"""
