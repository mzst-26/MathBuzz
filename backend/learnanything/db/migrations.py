#the database schema as append only migrations, tracked with PRAGMA user_version
from .schema_engagement import engagementMigration
from .schema_knowledge import knowledgeMigration
from .schema_sharing import sharingMigration


migrationScripts = [
    #migration 1, the first schema
    """
    CREATE TABLE spaces (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        goal TEXT NOT NULL DEFAULT '',
        profile_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE TABLE documents (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        filename TEXT NOT NULL,
        kind TEXT NOT NULL,
        size INTEGER NOT NULL,
        sha256 TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        error TEXT,
        pages INTEGER NOT NULL DEFAULT 0,
        title TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        extractor TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL
    );
    CREATE INDEX documents_space ON documents(space_id);
    CREATE TABLE chunks (
        id INTEGER PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        ordinal INTEGER NOT NULL,
        heading TEXT NOT NULL DEFAULT '',
        page INTEGER,
        page_end INTEGER,
        text TEXT NOT NULL,
        tokens INTEGER NOT NULL,
        embedding BLOB
    );
    CREATE INDEX chunks_doc ON chunks(document_id, ordinal);
    CREATE INDEX chunks_space ON chunks(space_id);
    CREATE VIRTUAL TABLE chunks_fts USING fts5(
        text, heading, content='chunks', content_rowid='id', tokenize='porter unicode61'
    );
    CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN
        INSERT INTO chunks_fts(rowid, text, heading) VALUES (new.id, new.text, new.heading);
    END;
    CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN
        INSERT INTO chunks_fts(chunks_fts, rowid, text, heading) VALUES ('delete', old.id, old.text, old.heading);
    END;
    CREATE TABLE concepts (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        key TEXT NOT NULL,
        summary TEXT NOT NULL DEFAULT '',
        difficulty REAL NOT NULL DEFAULT 0,
        importance REAL NOT NULL DEFAULT 0.5,
        bloom TEXT NOT NULL DEFAULT 'understand',
        origin TEXT NOT NULL DEFAULT 'goal',
        status TEXT NOT NULL DEFAULT 'active',
        position INTEGER NOT NULL DEFAULT 0,
        embedding BLOB,
        created_at REAL NOT NULL,
        UNIQUE(space_id, key)
    );
    CREATE TABLE concept_edges (
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        src TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        dst TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        kind TEXT NOT NULL DEFAULT 'prereq',
        weight REAL NOT NULL DEFAULT 1,
        PRIMARY KEY (src, dst, kind)
    );
    CREATE TABLE concept_sources (
        concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
        PRIMARY KEY (concept_id, chunk_id)
    );
    CREATE TABLE mastery (
        concept_id TEXT PRIMARY KEY REFERENCES concepts(id) ON DELETE CASCADE,
        space_id TEXT NOT NULL,
        theta REAL NOT NULL DEFAULT 0,
        variance REAL NOT NULL DEFAULT 1.5,
        attempts INTEGER NOT NULL DEFAULT 0,
        correct INTEGER NOT NULL DEFAULT 0,
        streak INTEGER NOT NULL DEFAULT 0,
        exposures INTEGER NOT NULL DEFAULT 0,
        card_json TEXT,
        due_at REAL,
        last_seen REAL
    );
    CREATE TABLE misconceptions (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        concept_id TEXT REFERENCES concepts(id) ON DELETE CASCADE,
        description TEXT NOT NULL,
        evidence TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'active',
        count INTEGER NOT NULL DEFAULT 1,
        created_at REAL NOT NULL,
        resolved_at REAL
    );
    CREATE TABLE messages (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        role TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'chat',
        content TEXT NOT NULL,
        concept_id TEXT,
        meta_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL
    );
    CREATE INDEX messages_space ON messages(space_id, created_at);
    CREATE TABLE questions (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        qtype TEXT NOT NULL,
        prompt TEXT NOT NULL,
        data_json TEXT NOT NULL,
        bloom TEXT NOT NULL DEFAULT 'understand',
        difficulty REAL NOT NULL DEFAULT 0,
        created_at REAL NOT NULL
    );
    CREATE TABLE attempts (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
        concept_id TEXT NOT NULL,
        response TEXT NOT NULL,
        score REAL NOT NULL,
        confidence INTEGER,
        hints_used INTEGER NOT NULL DEFAULT 0,
        feedback_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL
    );
    CREATE INDEX attempts_concept ON attempts(concept_id, created_at);
    CREATE TABLE lessons (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
        strategy TEXT NOT NULL,
        content TEXT NOT NULL,
        meta_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL
    );
    CREATE TABLE strategy_stats (
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        strategy TEXT NOT NULL,
        alpha REAL NOT NULL DEFAULT 1,
        beta REAL NOT NULL DEFAULT 1,
        PRIMARY KEY (space_id, strategy)
    );
    CREATE TABLE jobs (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        space_id TEXT,
        ref_id TEXT,
        status TEXT NOT NULL DEFAULT 'queued',
        progress REAL NOT NULL DEFAULT 0,
        message TEXT NOT NULL DEFAULT '',
        error TEXT,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE TABLE events (
        id INTEGER PRIMARY KEY,
        space_id TEXT,
        kind TEXT NOT NULL,
        payload_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL
    );
    CREATE INDEX events_space ON events(space_id, created_at);
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    #migration 2, a question can be answered once even when answers arrive together
    """
    DELETE FROM attempts WHERE rowid NOT IN (SELECT MIN(rowid) FROM attempts GROUP BY question_id);
    CREATE UNIQUE INDEX attempts_one_per_question ON attempts(question_id);
    """,
    #migration 3, the module system with units, goals, step signals and coding exercises
    """
    CREATE TABLE units (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        title TEXT NOT NULL,
        short TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT 'lesson',
        summary TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'planned',
        progress REAL NOT NULL DEFAULT 0,
        error TEXT,
        page_json TEXT,
        outline_json TEXT,
        concept_ids_json TEXT NOT NULL DEFAULT '[]',
        goal_ids_json TEXT NOT NULL DEFAULT '[]',
        document_ids_json TEXT NOT NULL DEFAULT '[]',
        source_refs_json TEXT NOT NULL DEFAULT '[]',
        studied INTEGER NOT NULL DEFAULT 0,
        instructions TEXT NOT NULL DEFAULT '',
        pending_sections_json TEXT NOT NULL DEFAULT '[]',
        requested_at REAL,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE INDEX units_space ON units(space_id, position);
    CREATE TABLE goals (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'milestone',
        description TEXT NOT NULL DEFAULT '',
        weight REAL,
        due_at REAL,
        status TEXT NOT NULL DEFAULT 'open',
        unit_ids_json TEXT NOT NULL DEFAULT '[]',
        created_at REAL NOT NULL
    );
    CREATE INDEX goals_space ON goals(space_id);
    CREATE TABLE step_events (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
        step_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        value TEXT NOT NULL DEFAULT '',
        text TEXT NOT NULL DEFAULT '',
        verdict TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL
    );
    CREATE INDEX step_events_unit ON step_events(unit_id, step_id, created_at);
    CREATE TABLE exercises (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        unit_id TEXT REFERENCES units(id) ON DELETE CASCADE,
        concept_id TEXT,
        lang TEXT NOT NULL,
        title TEXT NOT NULL,
        prompt TEXT NOT NULL,
        starter TEXT NOT NULL DEFAULT '',
        solution TEXT NOT NULL DEFAULT '',
        tests TEXT NOT NULL DEFAULT '[]',
        test_names_json TEXT NOT NULL DEFAULT '[]',
        rubric_json TEXT NOT NULL DEFAULT '[]',
        hint TEXT NOT NULL DEFAULT '',
        explanation TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL
    );
    CREATE TABLE exercise_attempts (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        exercise_id TEXT NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
        code TEXT NOT NULL,
        passed INTEGER NOT NULL DEFAULT 0,
        ran INTEGER NOT NULL DEFAULT 0,
        score REAL NOT NULL DEFAULT 0,
        result_json TEXT NOT NULL DEFAULT '{}',
        created_at REAL NOT NULL
    );
    CREATE INDEX exercise_attempts_ex ON exercise_attempts(exercise_id, created_at);
    ALTER TABLE concepts ADD COLUMN unit_id TEXT REFERENCES units(id) ON DELETE SET NULL;
    """,
    #migration 4, explainer videos with one row per version and one row per scene
    """
    CREATE TABLE videos (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
        section_id TEXT NOT NULL,
        step_id TEXT,
        target TEXT NOT NULL,
        scope TEXT NOT NULL CHECK (scope IN ('section', 'step')),
        version INTEGER NOT NULL,
        kind TEXT NOT NULL DEFAULT 'new' CHECK (kind IN ('new', 'edit')),
        mode TEXT,
        base_version INTEGER,
        scene_index INTEGER,
        note TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'queued',
        progress REAL NOT NULL DEFAULT 0,
        message TEXT NOT NULL DEFAULT '',
        plan_json TEXT,
        source_hash TEXT NOT NULL DEFAULT '',
        error TEXT,
        feedback TEXT,
        feedback_note TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        started_at REAL,
        finished_at REAL,
        UNIQUE (unit_id, target, version)
    );
    CREATE INDEX videos_unit ON videos(unit_id, target, version);
    CREATE INDEX videos_status ON videos(status, created_at);
    CREATE TABLE video_scenes (
        video_id TEXT NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
        idx INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'planned',
        title TEXT NOT NULL DEFAULT '',
        move TEXT NOT NULL DEFAULT '',
        idea TEXT NOT NULL DEFAULT '',
        recipe TEXT NOT NULL DEFAULT '',
        slots_json TEXT,
        spec_source TEXT,
        narration TEXT NOT NULL DEFAULT '',
        says_json TEXT NOT NULL DEFAULT '[]',
        takeaways_json TEXT NOT NULL DEFAULT '[]',
        issues_json TEXT NOT NULL DEFAULT '[]',
        kept INTEGER NOT NULL DEFAULT 0,
        model TEXT,
        ms INTEGER,
        updated_at REAL NOT NULL,
        PRIMARY KEY (video_id, idx)
    );
    """,
    #migration 5, every version of a section the background improver wrote, kept or rejected
    """
    CREATE TABLE section_revisions (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
        section_id TEXT NOT NULL,
        rev INTEGER,
        page_section_json TEXT NOT NULL DEFAULT '{}',
        base_hash TEXT NOT NULL DEFAULT '',
        pass_kind TEXT NOT NULL,
        models_json TEXT NOT NULL DEFAULT '{}',
        scores_json TEXT NOT NULL DEFAULT '{}',
        summary TEXT NOT NULL DEFAULT '',
        accepted INTEGER NOT NULL DEFAULT 0,
        reason TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        UNIQUE (unit_id, section_id, rev)
    );
    CREATE INDEX section_revisions_unit ON section_revisions(unit_id, section_id, created_at);
    CREATE INDEX section_revisions_space ON section_revisions(space_id, created_at);
    """,
    #migration 6, revisions tied to the content chain, and a retry time and failure count for units
    """
    ALTER TABLE section_revisions ADD COLUMN build_id TEXT NOT NULL DEFAULT '';
    ALTER TABLE section_revisions ADD COLUMN chain TEXT NOT NULL DEFAULT '';
    ALTER TABLE section_revisions ADD COLUMN content_hash TEXT NOT NULL DEFAULT '';
    CREATE INDEX section_revisions_chain ON section_revisions(unit_id, section_id, chain, rev);
    ALTER TABLE units ADD COLUMN retry_at REAL;
    ALTER TABLE units ADD COLUMN fails INTEGER NOT NULL DEFAULT 0;
    """,
    #migration 7, the tutor scoreboard with ratings and Compare votes, automatic adjustments and memory
    #ratings and votes are about models, so they stay when a module is deleted
    """
    CREATE TABLE tutor_ratings (
        id TEXT PRIMARY KEY,
        space_id TEXT,
        model TEXT NOT NULL,
        rating INTEGER NOT NULL,
        reasons_json TEXT NOT NULL DEFAULT '[]',
        note TEXT NOT NULL DEFAULT '',
        mode TEXT NOT NULL DEFAULT '',
        tok_per_s REAL,
        latency_ms INTEGER,
        gen_tokens INTEGER,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE INDEX tutor_ratings_model ON tutor_ratings(model);
    CREATE TABLE tutor_arena (
        id TEXT PRIMARY KEY,
        space_id TEXT,
        message_id TEXT,
        mode TEXT NOT NULL DEFAULT '',
        question TEXT NOT NULL DEFAULT '',
        a_model TEXT NOT NULL,
        b_model TEXT NOT NULL,
        a_text TEXT NOT NULL DEFAULT '',
        b_text TEXT NOT NULL DEFAULT '',
        vote TEXT,
        a_tok_per_s REAL,
        b_tok_per_s REAL,
        a_latency_ms INTEGER,
        b_latency_ms INTEGER,
        a_gen_tokens INTEGER,
        b_gen_tokens INTEGER,
        created_at REAL NOT NULL,
        voted_at REAL
    );
    CREATE TABLE tutor_adapt (
        model TEXT PRIMARY KEY,
        since REAL NOT NULL DEFAULT 0,
        rules_json TEXT NOT NULL DEFAULT '{}',
        updated_at REAL NOT NULL
    );
    CREATE TABLE tutor_memory (
        id TEXT PRIMARY KEY,
        space_id TEXT REFERENCES spaces(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        text TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'user',
        page TEXT NOT NULL DEFAULT '',
        step TEXT NOT NULL DEFAULT '',
        used INTEGER NOT NULL DEFAULT 0,
        last REAL,
        pinned INTEGER NOT NULL DEFAULT 0,
        created REAL NOT NULL
    );
    CREATE INDEX tutor_memory_space ON tutor_memory(space_id);
    """,
    #migration 8, the course knowledge graph (db/schema_knowledge.py)
    knowledgeMigration,
    #migration 9, feedback, engagement events and the learner profile (db/schema_engagement.py)
    engagementMigration,
    #migration 10, course packages and imports (db/schema_sharing.py)
    sharingMigration,
]
