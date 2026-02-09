-- Memory Schema for Markov/EVFrontRunner
-- Run with: sqlite3 bet.db < src/db/memory_schema.sql

-- Episodic, semantic, and procedural memories
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Memory classification
    memory_type TEXT NOT NULL CHECK(memory_type IN ('episodic', 'semantic', 'procedural')),
    -- episodic: specific events/experiences ("BetOnline limited my account on 2024-01-15")
    -- semantic: facts/knowledge ("BetOnline limits after ~50 winning bets")
    -- procedural: how-to knowledge ("To refresh auth, run fetch_betonline_auth.py")

    -- Content
    content TEXT NOT NULL,
    context TEXT,  -- JSON: surrounding context when memory was formed
    source TEXT,   -- Where this came from: 'observation', 'inference', 'user_input'

    -- Retrieval metadata
    importance REAL DEFAULT 0.5 CHECK(importance >= 0 AND importance <= 1),
    confidence REAL DEFAULT 0.8 CHECK(confidence >= 0 AND confidence <= 1),
    last_accessed TIMESTAMP,
    access_count INTEGER DEFAULT 0,

    -- Semantic search (for future embedding support)
    embedding BLOB,

    -- Organization
    tags TEXT,  -- Comma-separated: "betonline,limits,account-management"
    related_bet_ids TEXT,  -- JSON array of related bet IDs
    related_memory_ids TEXT  -- JSON array of linked memories (Zettelkasten style)
);

-- Session context for continuity
CREATE TABLE IF NOT EXISTS session_context (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,

    -- Session summary
    summary TEXT,
    goals TEXT,  -- JSON: what we were trying to accomplish

    -- What happened
    key_decisions TEXT,  -- JSON array of decisions made
    files_modified TEXT,  -- JSON array of file paths
    commands_run TEXT,    -- JSON array of commands executed
    bets_placed TEXT,     -- JSON array of bet IDs

    -- Continuation data
    next_actions TEXT,  -- JSON: what to do next session
    blockers TEXT,      -- JSON: what's blocking progress

    -- Token tracking (for Codex/Gemini budget)
    tokens_used_claude INTEGER DEFAULT 0,
    tokens_used_codex INTEGER DEFAULT 0,
    tokens_used_gemini INTEGER DEFAULT 0
);

-- Agent task queue (for autonomous work)
CREATE TABLE IF NOT EXISTS agent_task (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    scheduled_for TIMESTAMP,
    completed_at TIMESTAMP,

    -- Task definition
    task_type TEXT NOT NULL,  -- 'scrape', 'grade', 'repair', 'analyze', 'alert'
    description TEXT NOT NULL,
    parameters TEXT,  -- JSON: task-specific params

    -- Execution
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    result TEXT,      -- JSON: outcome
    error TEXT,       -- Error message if failed
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,

    -- Delegation
    delegated_to TEXT,  -- 'claude', 'codex', 'gemini', 'self'
    priority INTEGER DEFAULT 5 CHECK(priority >= 1 AND priority <= 10)
);

-- Knowledge graph edges (for Zettelkasten-style linking)
CREATE TABLE IF NOT EXISTS memory_link (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_memory_id INTEGER NOT NULL,
    target_memory_id INTEGER NOT NULL,
    link_type TEXT NOT NULL,  -- 'supports', 'contradicts', 'elaborates', 'causes', 'relates'
    strength REAL DEFAULT 0.5,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (source_memory_id) REFERENCES memory(id),
    FOREIGN KEY (target_memory_id) REFERENCES memory(id),
    UNIQUE(source_memory_id, target_memory_id, link_type)
);

-- Indexes for fast retrieval
CREATE INDEX IF NOT EXISTS idx_memory_type ON memory(memory_type);
CREATE INDEX IF NOT EXISTS idx_memory_importance ON memory(importance DESC);
CREATE INDEX IF NOT EXISTS idx_memory_created ON memory(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_memory_accessed ON memory(last_accessed DESC);
CREATE INDEX IF NOT EXISTS idx_memory_tags ON memory(tags);

CREATE INDEX IF NOT EXISTS idx_session_id ON session_context(session_id);
CREATE INDEX IF NOT EXISTS idx_session_started ON session_context(started_at DESC);

CREATE INDEX IF NOT EXISTS idx_task_status ON agent_task(status);
CREATE INDEX IF NOT EXISTS idx_task_scheduled ON agent_task(scheduled_for);
CREATE INDEX IF NOT EXISTS idx_task_priority ON agent_task(priority DESC);

CREATE INDEX IF NOT EXISTS idx_link_source ON memory_link(source_memory_id);
CREATE INDEX IF NOT EXISTS idx_link_target ON memory_link(target_memory_id);

-- Triggers for auto-update timestamps
CREATE TRIGGER IF NOT EXISTS memory_updated
    AFTER UPDATE ON memory
    BEGIN
        UPDATE memory SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
    END;

-- Views for common queries
CREATE VIEW IF NOT EXISTS v_recent_memories AS
    SELECT * FROM memory
    ORDER BY created_at DESC
    LIMIT 100;

CREATE VIEW IF NOT EXISTS v_important_memories AS
    SELECT * FROM memory
    WHERE importance >= 0.7
    ORDER BY importance DESC, access_count DESC;

CREATE VIEW IF NOT EXISTS v_pending_tasks AS
    SELECT * FROM agent_task
    WHERE status = 'pending'
    AND (scheduled_for IS NULL OR scheduled_for <= datetime('now'))
    ORDER BY priority DESC, created_at ASC;

CREATE VIEW IF NOT EXISTS v_betting_knowledge AS
    SELECT * FROM memory
    WHERE memory_type = 'semantic'
    AND (tags LIKE '%bet%' OR tags LIKE '%book%' OR tags LIKE '%odds%')
    ORDER BY confidence DESC, importance DESC;
