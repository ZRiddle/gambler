# Markov Max Capacity Upgrade Guide

## The Magic That Already Exists

Based on deep research across the Claude Code / OpenClaw ecosystem, here's everything battle-tested that Markov should adopt **immediately**.

---

## 🏆 Tier 1: Install These TODAY

### 1. Superpowers Framework (obra/superpowers)
**The most battle-tested skill framework in production**

```bash
# Install via Claude Code
/plugin marketplace add obra/superpowers-marketplace
/plugin install superpowers@superpowers-marketplace
```

**What it gives Markov:**
- `/brainstorm` - Structured ideation
- `/write-plan` - Implementation planning
- `/execute-plan` - Autonomous execution
- TDD enforcement (RED-GREEN-REFACTOR)
- 20+ core skills for debugging, collaboration, code review

**Source:** [github.com/obra/superpowers](https://github.com/obra/superpowers)

---

### 2. Claude Code Scheduler (Cron for Agents)
**Scheduled autonomous execution - this is what makes Markov proactive**

```bash
/plugin marketplace add jshchnz/claude-code-scheduler
/plugin install scheduler@claude-code-scheduler
```

**Configuration** (`.claude/schedules.json`):
```json
{
  "schedules": [
    {
      "id": "grade-bets",
      "name": "Grade Settled Bets",
      "enabled": true,
      "trigger": "cron",
      "expression": "0 */4 * * *",
      "timezone": "America/New_York",
      "command": "Run grade_bets_standalone.py and update bet.db",
      "workingDirectory": "/Users/sterlingblood/Repos/gambler",
      "timeout": 300
    },
    {
      "id": "refresh-auth",
      "name": "Refresh Sportsbook Auth",
      "enabled": true,
      "expression": "0 6 * * *",
      "command": "Run fetch_betonline_auth.py and fetch_pod_auth.py",
      "workingDirectory": "/Users/sterlingblood/Repos/gambler"
    },
    {
      "id": "heartbeat",
      "name": "Service Heartbeat",
      "enabled": true,
      "expression": "*/5 * * * *",
      "command": "Check if gm run is alive, restart if dead, log status"
    }
  ]
}
```

**Source:** [github.com/jshchnz/claude-code-scheduler](https://github.com/jshchnz/claude-code-scheduler)

---

### 3. Mem0 MCP (Cross-Session Memory)
**The memory layer that makes Markov remember everything**

```bash
pip install mem0ai
```

**MCP Configuration** (`~/.claude/settings.json`):
```json
{
  "mcpServers": {
    "memory": {
      "command": "npx",
      "args": ["-y", "@anthropic/mcp-server-memory"]
    },
    "mem0": {
      "command": "npx",
      "args": ["-y", "mem0-mcp-server"],
      "env": {
        "MEM0_DB_PATH": "/Users/sterlingblood/Repos/gambler/memory.db"
      }
    }
  }
}
```

**What Markov should remember:**
- Account heat levels per sportsbook
- Which scrapers broke and how they were fixed
- Successful betting patterns
- API endpoint changes and fixes
- Session context for continuity

**Source:** [github.com/mem0ai/mem0](https://github.com/mem0ai/mem0)

---

### 4. SQLite MCP (Direct Database Access)
**Query bet.db without Python overhead**

```json
{
  "mcpServers": {
    "sqlite": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "/Users/sterlingblood/Repos/gambler/bet.db"]
    }
  }
}
```

**Markov can now:**
- Query bets, events, lines directly
- Insert memories into memory tables
- Check account status instantly
- Run analytics on historical data

**Source:** [github.com/modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers)

---

## 🚀 Tier 2: Multi-Agent Orchestration

### 5. Oh My Claude (OMC) - Swarm Mode
**32 specialized agents with 40 skills, zero configuration**

```bash
git clone https://github.com/Yeachan-Heo/oh-my-claudecode.git ~/.claude/skills/omc
```

**Execution Modes for Markov:**
- **Autopilot**: Single agent, autonomous
- **Ultrapilot**: 3-5x parallel agents
- **Swarm**: Coordinated agent teams
- **Ecomode**: Token-efficient (use for routine tasks)

**Token Savings:** 30-50% through smart model routing

**Source:** [github.com/Yeachan-Heo/oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode)

---

### 6. Loki Mode (37-Agent Startup Builder)
**For when Markov needs to build something big autonomously**

```bash
git clone https://github.com/asklokesh/loki-mode.git ~/.claude/skills/loki-mode
```

**Key Pattern - RARV Cycle:**
1. **Reason** - Understand the task
2. **Act** - Execute
3. **Reflect** - Evaluate results
4. **Verify** - Confirm correctness

**Features:**
- Zero babysitting
- Auto-resume on rate limits
- Self-improving through learning
- Quality gates (2-3x improvement)

**Source:** [github.com/asklokesh/loki-mode](https://github.com/asklokesh/loki-mode)

---

### 7. Claude-Flow (Enterprise Swarm Intelligence)
**Production-grade multi-agent orchestration**

```bash
git clone https://github.com/ruvnet/claude-flow.git ~/.claude/skills/claude-flow
```

**TeammateTool Operations:**
- `spawnTeam` - Create specialized agent team
- `assignTask` - Distribute work
- `broadcastMessage` - Coordinate agents
- `voteOnDecision` - Consensus mechanisms

**Source:** [github.com/ruvnet/claude-flow](https://github.com/ruvnet/claude-flow)

---

## 🛡️ Tier 3: Self-Healing & Monitoring

### 8. ClaudeWatch (Automated Validation)
**Screenshot + DOM inspection for self-verification**

```bash
git clone https://github.com/PolarOrchid/ClaudeWatch.git ~/.claude/skills/claudewatch
claude-setup  # Auto-configures hooks
```

**What it validates:**
- Visual structure
- Content matching
- Accessibility
- Performance
- Forms and APIs
- Console errors

**Self-Healing:** Auto-triggers fixes via hooks when validation fails

**Source:** [github.com/PolarOrchid/ClaudeWatch](https://github.com/PolarOrchid/ClaudeWatch)

---

### 9. Pop-Heartbeat (Session Monitor)
**Detects stale sessions, spawns recovery daemons**

**Pattern:**
```
Session ends → Heartbeat stale (>5 min)
→ Daemon spawns headless Claude
→ Analyzes thinking blocks
→ Extracts learnings to memory
```

**Source:** [mcpmarket.com/session-heartbeat-monitor](https://mcpmarket.com/tools/skills/session-heartbeat-monitor)

---

### 10. Checkpointing + Rewind
**Built into Claude Code - use it!**

```
Esc + Esc = Quick undo
/rewind = Granular rollback
```

**Advanced:** [github.com/holasoymalva/claude-code-rewind](https://github.com/holasoymalva/claude-code-rewind)

---

## 🌐 Tier 4: Browser & Computer Use

### 11. Playwright MCP (Microsoft Official)
**Browser automation without vision models**

```bash
# Add to Claude Code
code --add-mcp '{"name":"playwright","command":"npx","args":["@playwright/mcp@latest"]}'
```

**Or in config:**
```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest"]
    }
  }
}
```

**Why Playwright over screenshots:**
- Uses accessibility tree (no vision model needed)
- Lightweight and fast
- LLM-friendly structured data

**Use for Markov:** Scraping sportsbook pages when APIs break

**Source:** [github.com/microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp)

---

### 12. Browser Use (Open Source)
**LLM-agnostic browser automation**

```bash
pip install browser-use
uvx playwright install chromium --with-deps --no-shell
```

**Quick start:**
```bash
uvx browser-use init --template default --output scraper_agent.py
```

**Source:** [github.com/browser-use/browser-use](https://github.com/browser-use/browser-use)

---

### 13. Agent S3 (72% Human-Level Performance)
**The best open-source GUI agent**

```bash
git clone https://github.com/simular-ai/Agent-S.git
```

**Performance:** 72.6% on OSWorld (surpasses human ~72%)

**Use for Markov:** Complex sportsbook interactions when Selenium fails

**Source:** [github.com/simular-ai/Agent-S](https://github.com/simular-ai/Agent-S)

---

## 💰 Tier 5: Trading & Data Analysis

### 14. Alpaca MCP (Market Data)
**Natural language trading interface**

```bash
# Add to MCP config
{
  "mcpServers": {
    "alpaca": {
      "command": "npx",
      "args": ["-y", "@alpacahq/mcp-server"],
      "env": {
        "ALPACA_API_KEY": "your-key",
        "ALPACA_SECRET_KEY": "your-secret"
      }
    }
  }
}
```

**Source:** [github.com/alpacahq/alpaca-mcp-server](https://github.com/alpacahq/alpaca-mcp-server)

---

### 15. AI-Trader (Backtesting Framework)
**20+ strategies, multi-market support**

```bash
git clone https://github.com/whchien/ai-trader.git
```

**Integrate with Markov for:** Backtesting betting strategies

**Source:** [github.com/whchien/ai-trader](https://github.com/whchien/ai-trader)

---

## 📊 Production Skills Collection

### 16. levnikolaevich/claude-code-skills
**86 production-ready skills**

```bash
git clone https://github.com/levnikolaevich/claude-code-skills.git ~/.claude/skills/production
```

**Categories:**
- Documentation (13 skills)
- Planning (7 skills)
- Task Management (4 skills)
- Execution (5 skills)
- Quality (8 skills)
- Audit (20 skills)
- Bootstrap (28 skills)

**Source:** [github.com/levnikolaevich/claude-code-skills](https://github.com/levnikolaevich/claude-code-skills)

---

## 🔧 Complete MCP Configuration

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "sqlite": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "/Users/sterlingblood/Repos/gambler/bet.db"]
    },
    "memory": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-memory"]
    },
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/Users/sterlingblood/Repos/gambler"]
    },
    "github": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-github"],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"
      }
    },
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest"]
    },
    "slack": {
      "command": "npx",
      "args": ["-y", "@korotovsky/slack-mcp-server"],
      "env": {
        "SLACK_BOT_TOKEN": "${SLACK_TOKEN}"
      }
    }
  }
}
```

---

## 🎯 Markov-Specific Betting Skills to Create

Based on what the community has built, create these skills:

### ev-calculator
```markdown
# .claude/skills/ev-calculator/SKILL.md
---
name: ev-calculator
trigger: auto
---

Calculate expected value from POD alerts.

## Formula
EV = (implied_prob * decimal_odds) - 1

## Database Queries
SELECT * FROM pod_alert WHERE id = ?;
SELECT * FROM best_line WHERE event_id = ?;
```

### scraper-repair
```markdown
# .claude/skills/scraper-repair/SKILL.md
---
name: scraper-repair
trigger: manual
---

Self-healing scraper using Claude's HTML understanding.

## Pattern
1. Detect scraper failure (error rate > 20%)
2. Feed raw HTML to Claude
3. Claude identifies new selectors/endpoints
4. Update scraper code
5. Test and commit
```

### account-monitor
```markdown
# .claude/skills/account-monitor/SKILL.md
---
name: account-monitor
trigger: scheduled
---

Monitor account heat across sportsbooks.

## Thresholds
- Warning: 40 winning bets
- Alert: 60 winning bets
- Critical: Account limited

## Actions
- Log to memory
- Alert via Slack
- Suggest rotation strategy
```

---

## 📈 What Markov Becomes

After these upgrades, Markov will have:

| Capability | Before | After |
|------------|--------|-------|
| Memory | File-based, fragile | SQLite + Mem0, persistent |
| Scheduling | Cron + manual | Autonomous scheduled tasks |
| Self-healing | None | ClaudeWatch + hooks |
| Browser control | Selenium only | Playwright + Agent S3 |
| Multi-agent | Single thread | Swarm mode (5+ parallel) |
| Token efficiency | ~100% | ~50% (smart routing) |
| Monitoring | Manual | Real-time dashboards |
| Rollback | Git only | Checkpointing + rewind |

---

## 🚀 Installation Script

Run this to set up everything:

```bash
#!/bin/bash
# markov_upgrade.sh

echo "=== Markov Max Capacity Upgrade ==="

# 1. Install Superpowers
echo "Installing Superpowers..."
claude code -c "/plugin marketplace add obra/superpowers-marketplace"
claude code -c "/plugin install superpowers@superpowers-marketplace"

# 2. Install Scheduler
echo "Installing Scheduler..."
claude code -c "/plugin marketplace add jshchnz/claude-code-scheduler"
claude code -c "/plugin install scheduler@claude-code-scheduler"

# 3. Install Mem0
echo "Installing Mem0..."
pip install mem0ai --break-system-packages

# 4. Clone skill repos
echo "Cloning skills..."
mkdir -p ~/.claude/skills
git clone https://github.com/Yeachan-Heo/oh-my-claudecode.git ~/.claude/skills/omc
git clone https://github.com/asklokesh/loki-mode.git ~/.claude/skills/loki-mode
git clone https://github.com/levnikolaevich/claude-code-skills.git ~/.claude/skills/production
git clone https://github.com/PolarOrchid/ClaudeWatch.git ~/.claude/skills/claudewatch

# 5. Install browser tools
echo "Installing browser tools..."
pip install browser-use --break-system-packages
uvx playwright install chromium --with-deps --no-shell

# 6. Install MCP servers
echo "Installing MCP servers..."
npm install -g @modelcontextprotocol/server-sqlite
npm install -g @modelcontextprotocol/server-memory
npm install -g @modelcontextprotocol/server-filesystem
npm install -g @playwright/mcp

echo "=== Upgrade Complete ==="
echo "Next: Configure ~/.claude/settings.json with MCP servers"
```

---

## Sources

- [Superpowers](https://github.com/obra/superpowers) - Battle-tested skill framework
- [Claude Code Scheduler](https://github.com/jshchnz/claude-code-scheduler) - Cron for agents
- [Mem0](https://github.com/mem0ai/mem0) - Memory layer
- [Oh My Claude](https://github.com/Yeachan-Heo/oh-my-claudecode) - Swarm orchestration
- [Loki Mode](https://github.com/asklokesh/loki-mode) - 37-agent system
- [Claude-Flow](https://github.com/ruvnet/claude-flow) - Enterprise orchestration
- [ClaudeWatch](https://github.com/PolarOrchid/ClaudeWatch) - Self-healing validation
- [Playwright MCP](https://github.com/microsoft/playwright-mcp) - Browser automation
- [Agent S3](https://github.com/simular-ai/Agent-S) - 72% human-level GUI agent
- [awesome-mcp-servers](https://github.com/punkpeye/awesome-mcp-servers) - 400+ MCP servers
- [VoltAgent Skills](https://github.com/VoltAgent/awesome-agent-skills) - 200+ skills
- [Production Skills](https://github.com/levnikolaevich/claude-code-skills) - 86 skills

---

*This is the magic the community has built. Use it.*
