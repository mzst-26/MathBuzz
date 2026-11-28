#migration 9 of the v4 engagement area, feedback, profile corrections and the retention setting
#engagement events live in the existing events table (kinds start with engagement.), mastery and the rest are reused
engagementMigration = """
    CREATE TABLE feedback (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        target_kind TEXT NOT NULL,
        target_id TEXT NOT NULL,
        unit_id TEXT NOT NULL DEFAULT '',
        concept_id TEXT NOT NULL DEFAULT '',
        verdict TEXT NOT NULL CHECK (verdict IN ('up', 'down')),
        note TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        UNIQUE (space_id, target_kind, target_id)
    );
    CREATE INDEX feedback_space ON feedback(space_id, created_at);
    CREATE TABLE profile_corrections (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        state TEXT NOT NULL CHECK (state IN ('understood', 'struggling', 'gap')),
        created_at REAL NOT NULL,
        UNIQUE (space_id, concept_id)
    );
    CREATE TABLE engagement_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    CREATE INDEX events_kind ON events(kind, created_at)
"""
