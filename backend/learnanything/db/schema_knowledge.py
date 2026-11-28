#migration of the v4 knowledge area, owned by the knowledge workstream (docs/PLAN_V4.md), registered in migrations.py
#concepts, concept_edges, concept_sources and section_revisions are reused, these tables only add the section level
knowledgeMigration = """
    CREATE TABLE knowledge_sections (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
        section_id TEXT NOT NULL,
        position INTEGER NOT NULL DEFAULT 0,
        title TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        concepts_json TEXT NOT NULL DEFAULT '[]',
        content_hash TEXT NOT NULL DEFAULT '',
        version INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'ready',
        updated_at REAL NOT NULL,
        UNIQUE (unit_id, section_id)
    );
    CREATE INDEX knowledge_sections_space ON knowledge_sections(space_id, position);
    CREATE TABLE knowledge_links (
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        src TEXT NOT NULL REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        dst TEXT NOT NULL REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        PRIMARY KEY (src, dst, kind)
    );
    CREATE INDEX knowledge_links_dst ON knowledge_links(dst, kind);
    CREATE TABLE knowledge_terms (
        node_id TEXT NOT NULL REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        space_id TEXT NOT NULL,
        term_key TEXT NOT NULL,
        term TEXT NOT NULL,
        meaning TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (node_id, term_key)
    );
    CREATE INDEX knowledge_terms_key ON knowledge_terms(space_id, term_key);
    CREATE TABLE knowledge_sources (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        node_id TEXT NOT NULL REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        title TEXT NOT NULL DEFAULT '',
        url TEXT NOT NULL DEFAULT '',
        chunk_ids_json TEXT NOT NULL DEFAULT '[]',
        trust TEXT NOT NULL DEFAULT 'uncertain',
        created_at REAL NOT NULL,
        UNIQUE (node_id, kind, title, url)
    );
    CREATE TABLE knowledge_changes (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        node_id TEXT NOT NULL REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        version INTEGER NOT NULL,
        content_hash TEXT NOT NULL DEFAULT '',
        revision_id TEXT REFERENCES section_revisions(id) ON DELETE SET NULL,
        summary TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL
    );
    CREATE INDEX knowledge_changes_node ON knowledge_changes(node_id, version);
    CREATE TABLE knowledge_issues (
        id TEXT PRIMARY KEY,
        space_id TEXT NOT NULL REFERENCES spaces(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        rule TEXT NOT NULL,
        node_id TEXT REFERENCES knowledge_sections(id) ON DELETE CASCADE,
        other_id TEXT,
        term TEXT NOT NULL DEFAULT '',
        detail TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'open',
        fingerprint TEXT NOT NULL,
        created_at REAL NOT NULL,
        UNIQUE (space_id, fingerprint)
    );
"""
