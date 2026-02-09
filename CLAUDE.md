# EVFrontRunner (Gambler) - Automated Sports Betting System

## Project Overview
EVFrontRunner is an automated sports betting tool that identifies and places value bets across multiple sportsbooks. The system uses the PinnacleOddsDropper API to receive alerts about profitable betting opportunities based on expected value calculations, then automatically places bets on supported sportsbooks.

## Core Technologies
- **Python 3.11+** with **Poetry** for dependency management
- **SQLAlchemy** + **SQLite** (`bet.db`) for ORM and data storage
- **Typer** + **Rich** for CLI
- **Selenium** for browser-based sportsbook automation
- **XGBoost** for ML bet evaluation (v1 + v2 models)
- **Next.js 14** frontend dashboard (in `frontend/`)

## Architecture
```
gm/                          # CLI entry point
├── __main__.py             # Imports and runs the Typer app
└── main.py                 # All CLI commands (run, scrape, stats, arb, bal, auth-manage, shop, etc.)

src/
├── __init__.py
├── const.py                # Global constants (Market enum, etc.)
├── global_config.py        # Config loader (reads config.toml)
├── leagues.py              # Sport/league definitions
├── bet/                    # Betting engine
│   ├── amount.py          # Bet sizing (Kelly criterion integration)
│   ├── optimizer.py       # Kelly criterion optimizer
│   ├── auth_manager.py    # Sportsbook auth token management
│   ├── bet.py             # Core bet placement logic
│   ├── browsers.py        # Selenium browser pool
│   ├── service.py         # Betting service coordinator
│   └── utils.py           # Colored logging helpers
├── book/                   # Sportsbook integrations (one subdir per book)
│   ├── bovada/
│   ├── betonline/
│   ├── betwhale/
│   ├── everygame/
│   ├── sbetting/
│   ├── betus/
│   ├── betnow/
│   └── nitro/
├── data/                   # Data ingestion and grading
│   ├── grader.py          # Universal bet grading (spread/total/ML/asian)
│   └── grade_shadow_bets.py
├── db/                     # SQLAlchemy models and DB operations
│   ├── bet.py             # Bet model
│   ├── event.py           # Event model
│   ├── line.py            # Line/odds model
│   ├── pod_alert.py       # PodAlert model
│   ├── account_tracking.py # Account heat tracking
│   ├── cleanup.py         # Team name dedup
│   └── setup.py           # DB init/migration
├── line_shopping/          # Cross-book line comparison
│   ├── aggregator.py      # Odds aggregation
│   ├── monitor.py         # Steam move detection
│   └── router.py          # Smart bet routing
├── match_bet/              # Arbitrage detection
│   ├── arb.py
│   └── core.py
├── ml/                     # Machine learning
│   ├── core.py            # ML model core
│   ├── train.py           # v1 model training
│   ├── predict.py         # v1 prediction
│   ├── eval.py            # Model evaluation
│   ├── processors.py      # Feature processing
│   └── v2/               # ML v2 (sport-specific models)
│       ├── features.py
│       ├── pipeline.py
│       ├── validation.py
│       └── saved_models/  # model_nba.joblib, model_general.joblib, etc.
├── monitor/                # Health monitoring
│   └── heartbeat.py
├── pod/                    # PinnacleOddsDropper integration
│   ├── core.py            # Alert processing
│   ├── fetch.py           # Main run loop + data fetching
│   ├── maps.py            # Book/sport/function mappings
│   └── logger.py          # POD-specific logging
├── report/                 # Analytics and reporting
│   ├── stats.py           # Bet statistics
│   └── plots.py           # Chart generation
├── shadow/                 # Shadow (hypothetical) betting
│   ├── betting.py         # Strategy definitions + shadow bet logging
│   └── grading.py         # Shadow bet grading via scores API
└── utils/                  # Shared utilities
    ├── async_pool.py      # Subprocess pool (scrape/auth/bet in background)
    ├── config.py          # TOML config reader
    ├── crash_handler.py   # Crash detection and recovery
    ├── gm_logging.py      # Logging setup
    ├── odds.py            # Odds math (American ↔ decimal, implied prob)
    ├── amounts.py         # Bet amount rounding
    ├── proxy.py           # Residential proxy management
    └── ...                # name_map, market_map, special_team_map

data/                       # Runtime data (gitignored)
├── bet.db                 # SQLite database (WAL mode)
├── tokens/                # Auth token files per book
├── payments.json
└── profit_history.json

api/                        # FastAPI dashboard backend
├── main.py
├── routers/
└── services/

frontend/                   # Next.js 14 dashboard
├── app/
├── components/
└── hooks/

scripts/                    # Standalone analysis scripts
docs/                       # Documentation
config.toml.template        # Config template (copy to config.toml)
```

## Supported Sportsbooks
Bovada, BetOnline, EveryGame, SportsBetting, BetWhale, BetUS, BetNow, NitroBetting

## CLI Commands
```bash
poetry run gm run              # Main betting loop (fetches POD alerts, places bets)
poetry run gm run --no-bet     # Run loop without placing bets (shadow only)
poetry run gm scrape -s bovada # Scrape odds from a specific book
poetry run gm stats            # Performance analytics
poetry run gm stats --daily    # Daily breakdown
poetry run gm arb              # Search for arbitrage opportunities
poetry run gm bal              # Check balances across all active books
poetry run gm auth -s betonline # Refresh auth for a book
poetry run gm auth-manage status # Show auth token status for all books
poetry run gm eval             # Run ML model evaluation
poetry run gm shop aggregate   # Aggregate best lines across books
poetry run gm shop steam       # Monitor for steam moves
poetry run gm db init          # Initialize database
```

## API Server
```bash
cd api && poetry run uvicorn main:app --reload  # Start dashboard API
cd frontend && npm run dev                       # Start dashboard frontend
```

## Configuration
Edit `config.toml` to configure:
- Sportsbook credentials and active status
- Betting limits and bankroll
- Proxy settings
- Sport multipliers and edge thresholds
- ML model parameters

## Development Guidelines
- Keep secrets in `config.toml` (gitignored)
- Use `--no-bet` flag when testing the run loop
- Monitor account heat via `gm shop heat`
- All imports are absolute (`from src.bet.amount import ...`)
- Database is SQLite in `data/bet.db` (WAL mode enabled)
- Auth tokens live in `data/tokens/` — paths centralized in `src/const.py` (`DB_PATH`, `TOKEN_DIR`, `token_path()`)
- Test with `poetry run pytest test/ -x`
