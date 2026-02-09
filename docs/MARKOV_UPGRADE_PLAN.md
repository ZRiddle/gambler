# Markov Upgrade Plan: Leveraging OpenClaw Ecosystem

## Executive Summary

Rather than building from scratch, Markov should adopt battle-tested components from the [OpenClaw](https://github.com/openclaw/openclaw) (147k stars) and [VoltAgent](https://github.com/VoltAgent/awesome-agent-skills) ecosystems. This plan prioritizes **memory first** using SQLite persistence.

---

## Phase 1: Memory & Persistence (Week 1)

### Skills to Install from ClawHub/VoltAgent

| Skill | Source | Purpose | Install Command |
|-------|--------|---------|-----------------|
| **memory-system-v2** | VoltAgent | Fast semantic memory, JSON indexing, <20ms search | `clawhub install memory-system-v2` |
| **triple-memory** | OpenClaw | LanceDB + Git-Notes + file-based (three-tier) | `clawhub install triple-memory` |
| **noverload** | VoltAgent | Searchable knowledge brain with semantic search | `clawhub install noverload` |
| **context-manager** | OpenClaw | AI-powered context management for sessions | `clawhub install context-manager` |

### What Markov Can Do Autonomously

```markdown
## MARKOV SELF-TASKS: Memory Setup

1. **Create memory tables in bet.db**
   - Add `memory` table for episodic memories
   - Add `context` table for session contexts
   - Add `knowledge` table for semantic facts
   - Run: `sqlite3 bet.db < memory_schema.sql`

2. **Install memory skills**
   - Clone memory-system-v2 to .claude/skills/
   - Configure to use bet.db as backend
   - Test with: "Remember that BetOnline limits accounts after 50 winning bets"

3. **Create memory persistence cron**
   - Every 5 minutes: dump working memory to disk
   - On session end: consolidate to long-term
   - On session start: load relevant context

4. **Build memory index**
   - Index all existing bet.db data for semantic search
   - Create embeddings for past conversations
   - Link memories to betting outcomes
```

### What You (Sterling) Need to Do

1. **Choose memory backend**: SQLite extension or separate memory.db
2. **Set retention policy**: How long to keep memories? (recommend: 90 days hot, archive older)
3. **Review first memory dump**: Ensure no sensitive data leaking

### Memory Schema (for bet.db)

```sql
-- Add to bet.db
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    memory_type TEXT NOT NULL,  -- 'episodic', 'semantic', 'procedural'
    content TEXT NOT NULL,
    context TEXT,  -- JSON blob of surrounding context
    importance REAL DEFAULT 0.5,  -- 0-1 scale
    last_accessed TIMESTAMP,
    access_count INTEGER DEFAULT 0,
    embedding BLOB,  -- vector for semantic search
    tags TEXT  -- comma-separated
);

CREATE TABLE IF NOT EXISTS session_context (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    summary TEXT,
    key_decisions TEXT,  -- JSON array
    files_modified TEXT,  -- JSON array
    commands_run TEXT  -- JSON array
);

CREATE INDEX idx_memory_type ON memory(memory_type);
CREATE INDEX idx_memory_importance ON memory(importance);
CREATE INDEX idx_session_id ON session_context(session_id);
```

---

## Phase 2: Betting Domain Skills (Week 2)

### Custom Skills to Create

| Skill | Purpose | Markov Can Build? |
|-------|---------|-------------------|
| **ev-calculator** | Calculate EV from Pinnacle no-vig vs book odds | Yes |
| **line-watcher** | Monitor line movements, detect steam | Yes |
| **account-heat** | Track limiting risk per sportsbook | Yes |
| **bet-grader** | Automatically grade settled bets | Yes |
| **arb-finder** | Detect arbitrage opportunities | Yes |

### Skill Template for Markov

```markdown
# /Users/sterlingblood/Repos/gambler/.claude/skills/ev-calculator/SKILL.md

---
name: ev-calculator
description: Calculate expected value for betting opportunities
trigger: auto  # Loads when betting context detected
---

# EV Calculator Skill

## Purpose
Calculate expected value when comparing Pinnacle sharp odds to sportsbook prices.

## Usage
When evaluating a bet opportunity:
1. Get Pinnacle no-vig line from POD alert
2. Get current sportsbook price from bet.db
3. Calculate EV using: `EV = (prob * payout) - 1`

## Database Queries
```sql
-- Get current best line for an event
SELECT * FROM best_line WHERE event_id = ? ORDER BY ev DESC LIMIT 1;

-- Get POD alert details
SELECT * FROM pod_alert WHERE id = ? ;
```

## Example
User: "What's the EV on Lakers -3.5 at BetOnline?"
Response: Query bet.db for current line, compare to Pinnacle, return EV%.
```

### What Markov Can Do Autonomously

```markdown
## MARKOV SELF-TASKS: Betting Skills

1. **Create skill directory structure**
   mkdir -p .claude/skills/{ev-calculator,line-watcher,account-heat,bet-grader,arb-finder}

2. **Write SKILL.md for each**
   - Include database queries
   - Include calculation formulas
   - Include example interactions

3. **Test each skill**
   - Run sample queries against bet.db
   - Verify calculations match manual checks

4. **Create composite workflow skill**
   - Chains: POD alert → EV calc → line shop → bet decision
   - Logs decision reasoning to memory
```

---

## Phase 3: MCP Integrations (Week 2-3)

### MCPs to Install

| MCP Server | Purpose | Priority |
|------------|---------|----------|
| **sqlite-mcp** | Direct bet.db access without Python | High |
| **github-mcp** | PR/commit automation for gambler repo | High |
| **mem0-mcp** | Cross-session memory layer | Medium |
| **n8n-mcp** | Workflow automation (1000+ integrations) | Medium |
| **browser-mcp** | Sportsbook scraping backup | Low |

### MCP Configuration

Add to `~/.claude/settings.json` or project `.claude/settings.local.json`:

```json
{
  "mcpServers": {
    "sqlite": {
      "command": "uvx",
      "args": ["mcp-server-sqlite", "--db-path", "/Users/sterlingblood/Repos/gambler/bet.db"]
    },
    "github": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-github"],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"
      }
    },
    "memory": {
      "command": "npx",
      "args": ["-y", "mem0-mcp"],
      "env": {
        "MEM0_API_KEY": "${MEM0_API_KEY}"
      }
    }
  }
}
```

### What Markov Can Do Autonomously

```markdown
## MARKOV SELF-TASKS: MCP Setup

1. **Test SQLite MCP**
   - Query bet.db directly via MCP
   - Verify read/write access
   - Run: SELECT COUNT(*) FROM bet;

2. **Configure GitHub MCP**
   - Test with: gh repo view
   - Create test branch
   - Verify commit access

3. **Document MCP capabilities**
   - List available tools per MCP
   - Create quick reference in CLAUDE.md
```

---

## Phase 4: Autonomous Capabilities (Week 3-4)

### Capabilities Markov Should Develop

Based on [Clawdbot's strides](https://medium.com/@gemQueenx/clawdbot-ai-the-revolutionary-open-source-personal-assistant-transforming-productivity-in-2026-6ec5fdb3084f):

| Capability | Current State | Target State |
|------------|---------------|--------------|
| **Autonomous debugging** | Manual intervention | Self-fix broken scrapers |
| **Parallel research** | Sequential | Spawn sub-agents (Codex/Gemini) |
| **Scheduled work** | Cron + heartbeats | Proactive monitoring |
| **Tool composition** | Ad-hoc | Codified workflows |
| **Memory** | File-based, fragile | SQLite + semantic search |
| **Persistence** | Wake up fresh | Full session continuity |

### What Markov Can Do Autonomously

```markdown
## MARKOV SELF-TASKS: Autonomous Upgrades

1. **Create heartbeat system**
   - Check if gm run is alive every 5 min
   - Restart if dead
   - Log to memory

2. **Build scraper self-repair**
   - Detect when sportsbook API changes
   - Scrape frontend JS for new endpoints
   - Update code and test
   - Commit changes

3. **Implement parallel research**
   - Use Codex CLI for token-heavy analysis
   - Use Gemini CLI for quick lookups
   - Aggregate results

4. **Create proactive alerts**
   - High-EV opportunity detected
   - Account approaching limits
   - Unusual line movement
```

---

## Implementation Order

### Sterling Does:
1. [ ] Approve memory schema additions to bet.db
2. [ ] Set up MCP server credentials (GitHub token, etc.)
3. [ ] Review first batch of persisted memories
4. [ ] Decide on sub-agent token budget (Codex/Gemini allocation)

### Markov Does:
1. [ ] Install memory-system-v2 skill
2. [ ] Create memory tables in bet.db
3. [ ] Write betting domain skills (ev-calculator, etc.)
4. [ ] Test MCP integrations
5. [ ] Build heartbeat/monitoring system
6. [ ] Create scraper self-repair workflow
7. [ ] Document everything in CLAUDE.md

---

## Success Metrics

| Metric | Current | Target (30 days) |
|--------|---------|------------------|
| Session continuity | 0% (fresh each time) | 90% context retained |
| Self-fixed issues | 0/week | 5+/week |
| Memory retrieval | N/A | <50ms p99 |
| Parallel tasks | 1 at a time | 3 concurrent |
| Proactive actions | 0/day | 10+/day |

---

## Resources

- [OpenClaw GitHub](https://github.com/openclaw/openclaw) - Main repo (147k stars)
- [ClawHub Skills](https://github.com/openclaw/clawhub) - Skill directory
- [VoltAgent Skills](https://github.com/VoltAgent/awesome-agent-skills) - 200+ compatible skills
- [Memory in AI Agents Paper](https://hf.co/papers/2512.13564) - Research foundation
- [A-MEM Framework](https://github.com/agiresearch/A-mem) - Zettelkasten memory

---

*Generated: 2026-02-02*
*Next review: 2026-02-09*
