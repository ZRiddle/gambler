# EVFrontRunner (Gambler) - Automated Sports Betting System

## Project Overview
EVFrontRunner is an automated sports betting tool that identifies and places value bets across multiple sportsbooks. The system uses the PinnacleOddsDropper API to receive alerts about profitable betting opportunities based on expected value calculations, then automatically places bets on supported sportsbooks.

## Core Technologies
- **Python 3.11+**: Main programming language
- **Poetry**: Dependency management and virtual environment
- **SQLAlchemy**: Database ORM for bet tracking and data storage
- **Typer**: CLI framework with rich terminal output
- **Selenium**: Web automation for sportsbook interaction
- **SQLite**: Database for storing bets, events, lines, and alerts

## Key Features
- **Automated Value Betting**: Detects and places bets with positive expected value using Pinnacle's sharp odds as reference
- **Multi-Sportsbook Support**: Integrates with 8+ sportsbooks (Bovada, BetOnline, EveryGame, SportsBetting, BetWhale, BetUS, BetNow, NitroBetting)
- **Line Shopping**: Finds the best odds across multiple books for arbitrage and value opportunities
- **Machine Learning Integration**: Uses XGBoost models to evaluate bet quality and optimize bet amounts
- **Real-time Monitoring**: Continuous monitoring of odds movements and steam detection
- **Account Management**: Tracks account heat levels and betting limits to avoid detection

## Architecture
```
gm/                          # Main CLI entry point
├── __main__.py             # CLI commands and interface
├── auth.py                 # Authentication management
└── main.py                 # Core application logic

src/
├── pod/                    # PinnacleOddsDropper integration
│   ├── core.py            # Alert processing and odds data
│   ├── fetch.py           # Data fetching from POD API
│   └── maps.py            # Sport and market mappings
├── book/                   # Individual sportsbook implementations
│   └── auth.py            # Sportsbook authentication
├── bet/                    # Betting logic and automation
│   ├── bet.py             # Bet placement logic
│   ├── browsers.py        # Browser automation
│   ├── cli.py             # Betting CLI commands
│   └── service.py         # Betting service coordination
├── db/                     # Database models and operations
│   ├── bet.py             # Bet tracking models
│   ├── event.py           # Event and line models
│   ├── line.py            # Odds line models
│   ├── pod_alert.py       # Alert models
│   └── setup.py           # Database initialization
├── ml/                     # Machine learning components
│   ├── core.py            # ML model core
│   ├── train.py           # Model training
│   ├── predict.py         # Prediction engine
│   └── eval.py            # Model evaluation
├── line_shopping/          # Line comparison and arbitrage
│   ├── aggregator.py      # Odds aggregation
│   ├── monitor.py         # Line monitoring
│   └── router.py          # Routing logic
└── utils/                  # Utilities and helpers
    ├── config.py          # Configuration management
    ├── odds.py            # Odds calculations
    └── amounts.py         # Bet sizing calculations

config.toml                 # Main configuration file
data/                      # Data storage
├── payments.json          # Payment tracking
└── profit_history.json    # Profit history
```

## Supported Sportsbooks
- Bovada
- BetOnline  
- EveryGame
- SportsBetting
- BetWhale
- BetUS
- BetNow
- NitroBetting

## Commands for Claude
To work with this project effectively:

1. **Setup Environment**: 
   ```bash
   poetry install
   cp config.toml.template config.toml
   # Edit config.toml with your settings
   ```

2. **Main Commands**:
   ```bash
   poetry run gm run          # Main betting loop
   poetry run gm scrape       # Odds data collection
   poetry run gm stats        # Performance analytics  
   poetry run gm arb          # Arbitrage opportunities
   poetry run gm bal          # Account balance checking
   ```

3. **Database Management**:
   ```bash
   poetry run python -m src.db.setup  # Initialize database
   ```

## Development Guidelines
- **Risk Management**: Always test with small amounts first
- **Account Safety**: Monitor account heat levels and betting patterns
- **Configuration**: Keep sensitive data in config.toml (not in repo)
- **Logging**: Comprehensive logging for all betting activities
- **Testing**: Use test mode before live betting
- **Proxy Usage**: Configure residential proxies for geographic restrictions

## Key Components
- **Alert System**: Monitors PinnacleOddsDropper for value betting opportunities
- **Scraping Engine**: Collects odds and events from multiple sportsbooks
- **Betting Engine**: Automated bet placement with error handling and retry logic
- **Risk Management**: Account heat tracking and bet sizing optimization
- **Line Shopping**: Real-time odds comparison and arbitrage detection
- **ML Pipeline**: Model training and prediction for bet quality assessment

## Configuration
Edit `config.toml` to configure:
- Sportsbook credentials
- Betting limits and bankroll management
- Proxy settings
- Alert thresholds
- ML model parameters

## Safety Features
- Account heat level monitoring
- Bet sizing limits
- Geographic proxy rotation
- Session management
- Error handling and retry logic
- Comprehensive activity logging

## Machine Learning
- XGBoost models for bet evaluation
- Feature engineering from historical data
- Model retraining and validation
- Profit optimization algorithms

This system represents a sophisticated sports betting automation platform that combines data science, web scraping, and automated trading principles for systematic sports betting operations.

---

## Markov Agent System (OpenClaw Integration)

This project is managed by **Markov**, an autonomous agent built on Claude Code with OpenClaw patterns.

### Memory System
Markov has persistent memory via SQLite tables in `bet.db`:
- `memory` - Episodic, semantic, and procedural memories
- `session_context` - Session continuity data
- `agent_task` - Autonomous task queue
- `memory_link` - Knowledge graph connections

**Schema**: `src/db/memory_schema.sql`

### Key Documents
- **Upgrade Plan**: `docs/MARKOV_UPGRADE_PLAN.md` - Full implementation roadmap
- **Self-Tasks**: `docs/MARKOV_TASKS.md` - Tasks Markov can execute autonomously
- **Skills**: `.claude/skills/` - Domain-specific betting skills

### Memory Queries
```sql
-- Get recent memories
SELECT * FROM v_recent_memories;

-- Get betting knowledge
SELECT * FROM v_betting_knowledge;

-- Get pending tasks
SELECT * FROM v_pending_tasks;

-- Record a new memory
INSERT INTO memory (memory_type, content, importance, tags)
VALUES ('semantic', 'BetOnline limits after 50 wins', 0.9, 'betonline,limits');
```

### Sub-Agent Delegation
Markov uses multiple models to optimize tokens:
- **Claude** (primary): Decisions, complex reasoning, bet placement
- **Codex CLI**: Code analysis, refactoring, documentation
- **Gemini CLI**: Quick lookups, summarization, formatting

### Autonomous Capabilities
1. **Session Continuity**: Load context from previous sessions
2. **Self-Healing**: Detect and fix broken scrapers
3. **Proactive Monitoring**: Heartbeat checks every 5 min
4. **Memory Consolidation**: Nightly memory optimization

### For Future Sessions
On session start, Markov should:
1. Query `session_context` for last session's `next_actions`
2. Load high-importance memories from `v_important_memories`
3. Check `v_pending_tasks` for queued work
4. Run heartbeat check on all services