# Markov Self-Implementation Tasks

This document lists tasks Markov can execute autonomously to upgrade itself.
Copy each task block to Markov and let it run.

---

## Task 1: Initialize Memory System

**Markov, execute this task autonomously:**

```
OBJECTIVE: Set up persistent memory in bet.db

STEPS:
1. Run the memory schema migration:
   sqlite3 /Users/sterlingblood/Repos/gambler/bet.db < /Users/sterlingblood/Repos/gambler/src/db/memory_schema.sql

2. Verify tables created:
   sqlite3 bet.db "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%memory%' OR name LIKE '%session%' OR name LIKE '%task%';"

3. Seed with initial knowledge (insert these memories):
   - "BetOnline typically limits accounts after 50-100 winning bets" (semantic, importance=0.9)
   - "BetWhale has the slowest API response times" (semantic, importance=0.6)
   - "Always run fetch_betonline_auth.py before scraping BetOnline" (procedural, importance=0.95)
   - "POD alerts are most valuable in the first 30 seconds" (semantic, importance=0.85)

4. Test memory retrieval:
   SELECT * FROM v_betting_knowledge LIMIT 5;

5. Report success and any errors.
```

---

## Task 2: Install OpenClaw Skills

**Markov, execute this task autonomously:**

```
OBJECTIVE: Install memory and context management skills

STEPS:
1. Create skills directory structure:
   mkdir -p /Users/sterlingblood/Repos/gambler/.claude/skills/memory
   mkdir -p /Users/sterlingblood/Repos/gambler/.claude/skills/context-manager

2. If clawhub CLI available:
   clawhub install memory-system-v2
   clawhub install context-manager

3. If clawhub not available, clone directly:
   git clone https://github.com/VoltAgent/awesome-agent-skills.git /tmp/skills-repo
   cp -r /tmp/skills-repo/skills/memory-system-v2 /Users/sterlingblood/Repos/gambler/.claude/skills/

4. Create a simple memory skill SKILL.md if neither works:
   Write a SKILL.md that queries bet.db memory tables

5. Test skill loads in Claude Code:
   Verify skill appears in available skills list

6. Report which installation method worked.
```

---

## Task 3: Create Betting Domain Skills

**Markov, execute this task autonomously:**

```
OBJECTIVE: Create EVFrontRunner-specific skills

SKILLS TO CREATE:

### 3a. ev-calculator
Location: .claude/skills/ev-calculator/SKILL.md
Purpose: Calculate EV from POD alerts vs book odds
Key queries:
- SELECT * FROM pod_alert WHERE id = ?
- SELECT * FROM best_line WHERE event_id = ?
Formula: EV = (implied_prob * decimal_odds) - 1

### 3b. account-heat
Location: .claude/skills/account-heat/SKILL.md
Purpose: Track and warn about account limiting risk
Key queries:
- SELECT * FROM account_status ORDER BY updated_at DESC
- SELECT COUNT(*), SUM(CASE WHEN result='W' THEN 1 ELSE 0 END) FROM bet WHERE book_id = ?
Thresholds: Warn at 40 wins, Alert at 60 wins

### 3c. bet-grader
Location: .claude/skills/bet-grader/SKILL.md
Purpose: Automatically grade settled bets
Key queries:
- SELECT * FROM bet WHERE status = 'PLACED' AND event_time < datetime('now', '-4 hours')
Logic: Check final scores, update bet status to W/L/P

### 3d. line-watcher
Location: .claude/skills/line-watcher/SKILL.md
Purpose: Detect steam moves and line value
Key queries:
- SELECT * FROM line WHERE updated_at > datetime('now', '-5 minutes')
- Compare to Pinnacle no-vig for EV calculation

STEPS:
1. Create each skill directory
2. Write SKILL.md with description, queries, examples
3. Add any supporting scripts (Python for calculations)
4. Test each skill with real data from bet.db
5. Document in memory what each skill does

REPORT: List skills created and test results
```

---

## Task 4: Build Session Continuity

**Markov, execute this task autonomously:**

```
OBJECTIVE: Create session persistence so I don't wake up fresh

STEPS:
1. Create session start script (.claude/hooks/session_start.py):
   - Generate unique session_id
   - Load last session's next_actions from session_context
   - Load high-importance memories relevant to current date/time
   - Print "Resuming from session X, last action: Y"

2. Create session end script (.claude/hooks/session_end.py):
   - Summarize what was accomplished
   - Record key decisions made
   - List files modified
   - Set next_actions for future session
   - Insert into session_context table

3. Create memory consolidation script:
   - Run nightly via cron
   - Merge similar memories
   - Decay importance of unaccessed memories
   - Archive memories older than 90 days

4. Test the full cycle:
   - Start a session
   - Do some work
   - End session
   - Start new session
   - Verify context loaded

5. Add to crontab:
   0 3 * * * python /Users/sterlingblood/Repos/gambler/.claude/hooks/consolidate_memory.py

REPORT: Show session continuity working
```

---

## Task 5: Create Heartbeat Monitor

**Markov, execute this task autonomously:**

```
OBJECTIVE: Monitor gambler services and self-heal

STEPS:
1. Create heartbeat script (scripts/heartbeat.py):
   - Check if gm run process is alive
   - Check if bet.db is accessible
   - Check if POD auth token is valid
   - Check if sportsbook auth tokens are fresh

2. Create self-heal actions:
   - If gm run dead: restart it
   - If auth expired: run refresh script
   - If scraper failing: attempt repair or alert Sterling

3. Create alert system:
   - High priority: Service down, auth failed
   - Medium: Unusual betting patterns, high EV missed
   - Low: Daily summary, performance stats

4. Add to crontab (every 5 min):
   */5 * * * * python /Users/sterlingblood/Repos/gambler/scripts/heartbeat.py

5. Log all heartbeat results to agent_task table

REPORT: Show heartbeat running and one self-heal example
```

---

## Task 6: Build Parallel Research Capability

**Markov, execute this task autonomously:**

```
OBJECTIVE: Use Codex/Gemini CLI to parallelize work and save Claude tokens

DELEGATION RULES:
- Claude (primary): Decision-making, complex reasoning, bet placement
- Codex CLI: Code analysis, refactoring, documentation
- Gemini CLI: Quick lookups, summarization, data formatting

STEPS:
1. Test Codex CLI access:
   codex "List all Python files in src/book/"

2. Test Gemini CLI access:
   gemini "Summarize what EV betting is in 2 sentences"

3. Create delegation helper script:
   - Classify task type
   - Route to appropriate model
   - Aggregate results

4. Document in memory which tasks each model handles best

5. Create example workflow:
   "Analyze BetOnline scraper performance" ->
   - Codex: Read src/book/betonline/scrape.py, identify issues
   - Gemini: Summarize last 24h of scraping logs
   - Claude: Synthesize and decide on fixes

REPORT: Token usage comparison for a sample task
```

---

## Task 7: Create Scraper Self-Repair

**Markov, execute this task autonomously:**

```
OBJECTIVE: Automatically fix broken sportsbook scrapers

STEPS:
1. Detect scraper failures:
   - Monitor gm scrape output
   - Track error rates per book in agent_task table
   - Alert if error rate > 20%

2. Diagnosis workflow:
   a. Check if auth token expired -> refresh
   b. Check if API endpoint changed -> scrape frontend JS
   c. Check if rate limited -> back off
   d. Check if site structure changed -> update selectors

3. Create repair script for each book:
   - BetOnline: fetch_betonline_auth.py + endpoint discovery
   - Bovada: Similar pattern
   - etc.

4. Implement endpoint discovery:
   - Use browser automation to load sportsbook
   - Intercept network requests
   - Find new API endpoints
   - Update book config

5. Test with simulated failure:
   - Invalidate an auth token
   - Watch self-repair trigger
   - Verify recovery

6. Log all repairs to memory as procedural knowledge

REPORT: Demonstrate one self-repair cycle
```

---

## Verification Checklist

After Markov completes all tasks, verify:

- [ ] Memory tables exist in bet.db
- [ ] At least 10 memories seeded
- [ ] Skills directory populated
- [ ] Session continuity working
- [ ] Heartbeat cron running
- [ ] Codex/Gemini delegation tested
- [ ] Self-repair demonstrated

---

## Notes for Sterling

**What you need to provide:**
1. Approve memory schema (Task 1)
2. Provide GitHub token for MCP
3. Review Markov's first memory dump
4. Approve cron job installations
5. Set token budget for Codex/Gemini

**What Markov handles:**
- All implementation
- Testing
- Self-documentation
- Ongoing maintenance

---

*Give Markov one task at a time, or let it run through all sequentially.*
