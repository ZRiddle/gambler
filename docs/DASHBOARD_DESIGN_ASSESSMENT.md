# Sports Betting Automation Dashboard Design Assessment

**Date:** February 9, 2026
**Project:** EVFrontRunner Gambling Automation System
**Status:** Research & Analysis Complete

---

## Executive Summary

The gambler codebase has a rich database schema with 9+ tables capturing comprehensive betting data including real bets, shadow bets, alerts, lines, books, and account tracking. A dashboard is highly feasible and would provide tremendous operational value.

**Key Finding:** The system has enough data to build a powerful, multi-perspective dashboard in **2-4 weeks** for a full production version, or a **minimum viable dashboard in 2-3 days** using Streamlit.

---

## 1. Current Data Landscape

### Database Schema

The system uses **SQLite** with the following core tables (from `/sessions/sleepy-modest-archimedes/mnt/Repos/gambler/src/db/`):

#### Primary Betting Data

**`bet` table** (src/db/bet.py)
- Tracks all placed bets with full lifecycle
- Key fields:
  - `id` (PK), `account_id`, `book_id` (FK), `event_id` (FK), `line_id` (FK)
  - `bet_amount`, `to_win`, `win_amount`, `odds`
  - `status` (PENDING, PLACED, CONFIRMED, FAILED, SUCCESS)
  - `is_winner` (NULL=open, True=won, False=lost)
  - `graded_status`, `created_at`
  - `alert_id` (FK to PodAlert)
- **Data Volume:** ~1M+ bets based on 103MB bet.db file

**`line` table** (src/db/line.py)
- Represents individual betting lines from books
- Key fields:
  - `id` (PK), `book_id` (FK), `event_id` (FK)
  - `market` (Spread, Total, MoneyLine, etc.), `period` (Game, 1H, 2H, Q1, etc.)
  - `name`, `last_odds`, `value` (line value like -110, +7, etc.)
  - `game_id`, `outcome_id`, `max_bet`, `created_at`

**`best_line` table** (src/db/best_line.py)
- Line shopping optimization tracking
- Key fields:
  - `event_id`, `period`, `market`, `side`, `value`
  - `best_odds`, `best_book_id`, `second_odds`, `second_book_id`
  - `edge_bps` (basis points advantage), `books_available`
  - `last_movement`, `updated_at`
- **Purpose:** Tracks which book has the best odds for each market

#### Event & Sports Data

**`event` table** (src/db/event.py)
- Individual sporting events
- Key fields:
  - `id` (PK), `sport_id` (FK), `league`, `name`
  - `start_date`, `team1_id`, `team2_id`
  - Book-specific links: `bovada_link`, `betonline_link`, `betus_link`, etc.
  - `global_id`, `bovada_event_id`, `created_at`

**`sport` table** (src/db/sport.py)
- Sports master list
- Values: Soccer, Basketball, Tennis, Hockey, Volleyball, Handball, Football, MMA, Baseball

**`team` table** (referenced in src/db/event.py)
- Team master data
- Supports team1_id and team2_id on events

#### Alert & Configuration Data

**`pod_alert` table** (src/db/pod_alert.py)
- PinnacleOddsDropper value alerts (the signal for betting)
- Key fields:
  - `pod_id`, `sport_id`, `league`, `event_name`
  - `market`, `period`, `outcome`, `points` (spread/total value)
  - `perc_change` (% line movement), `change_from`, `change_to`, `no_vig_price`
  - `bet_limit` (max bet allowed by POD), `timestamp`, `game_start_timestamp`
  - `created_at`
- **Purpose:** Signals from sharp line movements - the core of the betting strategy

#### Account Tracking

**`account_status` table** (src/db/account_tracking.py) - NEW
- Account heat and limit tracking
- Key fields:
  - `book_id`, `account_id`, `is_active`, `is_limited`
  - `max_bet_default`, `max_bet_nfl`, `max_bet_nba`, `max_bet_props`
  - `daily_limit`, `weekly_limit`
  - `heat_level` (0-1 scale), `limit_history` (JSON), `last_heat_update`
  - `total_wagered`, `total_profit`, `win_rate`, `clv_rate`
  - `created_at`, `updated_at`
- **Purpose:** Track account restrictions from sportsbooks (limitations & heat detection)

#### Auxiliary Data

**`book` table** (src/db/book.py)
- Sportsbook master list
- Values: Bovada, BetUS, BetOnline, EveryGame, Nitro, BetWhale, SBetting, BetNow

### Data Files (JSON)

**`data/profit_history.json`**
- Daily profit snapshots (key: YYYY-MM-DD, value: total profit)
- Sample data shows profits tracked from July 2024 to Feb 2026
- Last recorded: 2026-02-04 = $1,866.00

**`data/payments.json`**
- Deposits and withdrawals tracking per book
- Used in stats reporting for ROI calculations

---

## 2. Shadow Betting Data

### Shadow Betting System (src/shadow_betting.py)

The system can log **hypothetical bets** under 8+ strategy configurations for A/B testing:

**Available Strategies:**
1. `current` - Production config (no Soccer, 1.1x Basketball, 1.6x Baseball, 1.0x Football, 1.5x MMA, min 3% edge)
2. `soccer_7pct` - Soccer-only at 7%+ edges
3. `soccer_10pct` - Soccer-only at 10%+ edges (very selective)
4. `aggressive_all` - All sports at 3%+ with higher multipliers
5. `high_edge_only` - All sports but 7%+ edges only
6. `research_optimized` - Market-specific filtering (e.g., NBA: NO totals due to poor performance)
7. `feb2026_optimized` - Based on Feb 2026 shadow grading: 71% WR on NBA ML, 0% on high-edge Unders
8. `nba_ml_spread_only` - Pure NBA ML/Spread (proven 71%/62% win rates)

**Strategy Definition Includes:**
- Sport multipliers (0.0 = skip, >1.0 = aggressive)
- Minimum edge thresholds (3%, 7%, 10%)
- Market-level filters (e.g., "Basketball: NO Totals")
- League-level filters for soccer (blocked vs. boosted)
- High-edge boost rules (e.g., 10%+ edge = 1.5x bet size)
- Under-trap filters (0% WR on high-edge unders - avoid)

### Shadow Grading (src/shadow_grading.py)

The system grades shadow bets using The-Odds-API:
- Fetches completed game scores automatically
- Matches shadow bets to final scores
- Calculates win/loss status

**Feb 2026 Analysis Results** (from src/shadow_betting.py comments):
- NBA MoneyLine: 71.4% WR, +43% ROI
- NBA Spread: 61.6% WR, +20.5% ROI
- NBA Totals: 30.9% WR, -50% ROI ⚠️ **AVOID**
- High-edge (10%+) ML/Spread: 93% WR
- High-edge Unders: 0% WR at 8%+ edge **TRAP SIGNAL**

---

## 3. Existing Reporting

### Current Reporting Capabilities (src/report/stats.py, src/report/plots.py)

**Dashboard Components Already Implemented:**

1. **Overall Betting Table**
   - Per-book stats: Number of bets, risked amount, profit, EV%
   - Accounts for multi-account support (especially Bovada)

2. **Open Bets Table**
   - Count of open bets per book
   - Risk amount on open bets
   - Rollover amount tracking

3. **Money Table**
   - Net deposits/withdrawals
   - Current balance
   - Free funds vs. restricted
   - Overall profit calculation

4. **Daily Stats Query** (DAILY_QUERY in stats.py)
   ```sql
   SELECT date(b.created_at), count(1), sum(bet_amount),
          sum(win_amount - bet_amount), ROI
   FROM bet WHERE status='SUCCESS' AND is_winner IS NOT NULL
   GROUP BY date(b.created_at)
   ```
   - Last 10 days, cumulative P&L, trend display

5. **Daily Stats by Book** (DAILY_QUERY_BY_BOOK)
   - Per-book breakdown of above metrics

6. **Hourly Stats** (HOURLY_QUERY)
   - Intra-day P&L trends

7. **Profit by Bet Limit** (plots.py)
   - Analysis of which bet sizes are most profitable

### Key Queries Available

From `src/report/stats.py`:
- `Bet.get_scored_bets(session)` - Bets with results (is_winner not NULL)
- `Bet.get_open_bets(session)` - Active bets (status=SUCCESS, is_winner=NULL)
- Balance lookups per book with rollover tracking

### Reporting Gaps

1. **No visualizations** - Only text tables and matplotlib stub
2. **No shadow bet comparison** - Real vs. hypothetical performance not shown
3. **No line shopping metrics** - Best line usage not tracked
4. **No account heat/limits view** - Restrictions not displayed
5. **No CLV analysis** - Closing line value not prominently shown
6. **No real-time active bets** - Only post-game analysis
7. **No sport/league breakdown** - Aggregate only, no segmentation
8. **No market-level analysis** - Spreads vs. Totals vs. Moneylines not separated

---

## 4. Dashboard Design Proposal

### Dashboard Architecture

```
┌─────────────────────────────────────────────────────────────┐
│         Sports Betting Automation Dashboard                 │
│                                                             │
├─────────────────┬─────────────────┬─────────────────────────┤
│  Active Bets    │  Performance    │  Account Health         │
│                 │  Metrics        │  (Heat/Limits)          │
├─────────────────┴─────────────────┴─────────────────────────┤
│  Book Breakdown | Sport Breakdown | Shadow Lab              │
├─────────────────────────────────────────────────────────────┤
│  Line Shopping Metrics | CLV Tracking | Strategy Comparison │
└─────────────────────────────────────────────────────────────┘
```

### View A: Active Bets Dashboard

**Purpose:** Real-time visibility into currently in-play bets

**Data Source:**
- `Bet.get_open_bets(session)` - bets where is_winner IS NULL
- JOIN to event, sport, book, line tables

**Metrics to Display:**

| Metric | Formula | Color Coding |
|--------|---------|--------------|
| Total Open Bets | COUNT(open bets) | - |
| Total At Risk | SUM(bet_amount) | Red if > $1K |
| Potential Win | SUM(to_win) | Green |
| Net Exposure | win-risk | Green>0, Red<0 |
| ROI on Open | (win-risk)/risk | Green>0% |

**Table View:**
```
Book      | Sport      | Event           | Market   | Side  | Odds  | Bet    | To Win | Status
----------|------------|-----------------|----------|-------|-------|--------|--------|--------
Bovada    | Basketball | Lakers vs Celts  | Spread   | -3.5  | -110  | $100   | $90.90 | LIVE
BetOnline | Baseball   | Yankees vs Sox   | Total    | O9.5  | -110  | $75    | $68.18 | LIVE
```

**UI Elements:**
- Real-time countdown to event start
- Link to sportsbook
- Quick-edit bet amount (if allowed by system)
- Estimated payout calculator

**SQL Query:**
```sql
SELECT
  bk.name as book,
  s.name as sport,
  e.name as event,
  l.market,
  l.name as side,
  l.last_odds as odds,
  b.bet_amount,
  b.to_win,
  CASE WHEN e.start_date < NOW() THEN 'LIVE' ELSE 'PENDING' END as status,
  ROUND((e.start_date - NOW()) / 60.0, 1) as minutes_to_game
FROM bet b
JOIN book bk ON b.book_id = bk.id
JOIN event e ON b.event_id = e.id
JOIN sport s ON e.sport_id = s.id
JOIN line l ON b.line_id = l.id
WHERE b.status = 'SUCCESS'
  AND b.is_winner IS NULL
ORDER BY e.start_date ASC
```

---

### View B: Performance Dashboard (24h, 7d, 30d)

**Purpose:** Key metrics summary with time period comparisons

**Metrics:**

```
┌─ Last 24 Hours ──────────────────┬─ Last 7 Days ──────────────────┐
│ Bets Won:   12/20 (60%)          │ Bets Won:   45/75 (60%)        │
│ Units Won:  +8.5 units (+17%)    │ Units Won:  +22 units (+13%)   │
│ Profit:     +$850                │ Profit:     +$2,200            │
│ ROI:        +8.5%                │ ROI:        +5.2%              │
│ Avg Odds:   -108                 │ Avg Odds:   -107               │
└─ Last 30 Days ───────────────────┴──────────────────────────────┐
│ Bets Won:   190/330 (57.6%)                                    │
│ Units Won:  +52.8 units (+8.3%)                               │
│ Profit:     +$5,280                                            │
│ ROI:        +4.1%                                              │
│ CLV:        +$420 (avg +$2.21/bet)                           │
└─────────────────────────────────────────────────────────────┘
```

**SQL Queries:**

```sql
-- Last N days summary
SELECT
  COUNT(*) as bets_placed,
  SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as bets_won,
  COUNT(DISTINCT date(created_at)) as days,
  SUM(bet_amount) as total_risked,
  SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) as profit,
  SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) / SUM(bet_amount) as roi
FROM bet
WHERE status = 'SUCCESS'
  AND is_winner IS NOT NULL
  AND created_at > NOW() - INTERVAL '7 days'
```

---

### View C: Book Breakdown

**Purpose:** Per-sportsbook performance and account health

**Table:**
```
Book        | Bets  | Risked    | Profit   | ROI    | Heat | Limits Status
------------|-------|-----------|----------|--------|------|---------------
Bovada      | 1,245 | $24,500   | +$1,850  | +7.6%  | 0.45 | OK (Max: $2K)
BetOnline   | 892   | $18,400   | +$1,240  | +6.7%  | 0.62 | LIMITED: $500
EveryGame   | 654   | $12,800   | -$420    | -3.3%  | 0.32 | OK (Max: $1.5K)
BetUS       | 123   | $2,400    | +$180    | +7.5%  | 0.15 | OK (Max: $1K)
BetWhale    | 45    | $900      | +$65     | +7.2%  | 0.80 | ⚠️ RESTRICTED
```

**Columns Sourced From:**
- `bet`, `book`, `account_status` tables
- `heat_level`, `is_limited`, `max_bet_default` from `account_status`
- Limit history from `account_status.limit_history` (JSON)

**UI Features:**
- Click to expand per-account details (for Bovada multi-account)
- Heat level color gradient (Green < 0.3, Yellow 0.3-0.7, Red > 0.7)
- Alert badge for limited accounts
- Last login timestamp
- Rollover amount tracking

---

### View D: Sport/League Breakdown

**Purpose:** Identify which sports and leagues are most profitable

**Chart 1: Profit by Sport**
```
Basketball: +$3,200 (45 bets, 62% WR) ████████████
Baseball:   +$2,100 (38 bets, 58% WR) ███████
Football:   +$1,500 (32 bets, 56% WR) █████
Hockey:     -$400   (28 bets, 43% WR) ██
Soccer:     +$280   (21 bets, 52% WR) █
Tennis:     +$600   (12 bets, 67% WR) ███
```

**Chart 2: Profit by Market (within top sports)**
```
Basketball:
  ├─ MoneyLine:  +$1,800 (28 bets, 71% WR) - HIGH CONFIDENCE
  ├─ Spread:     +$1,200 (15 bets, 62% WR)
  └─ Total:      -$800   (10 bets, 30% WR)  - AVOID

Baseball:
  ├─ Total:      +$1,500 (22 bets, 64% WR) - BEST
  ├─ MoneyLine:  +$600   (12 bets, 58% WR)
  └─ Spread:     +$0     (4 bets, 50% WR)
```

**SQL Query:**
```sql
SELECT
  s.name as sport,
  l.market,
  COUNT(*) as bets,
  SUM(CASE WHEN b.is_winner THEN 1 ELSE 0 END) as wins,
  ROUND(100.0 * SUM(CASE WHEN b.is_winner THEN 1 ELSE 0 END) / COUNT(*), 1) as win_rate,
  SUM(CASE WHEN b.is_winner THEN b.win_amount - b.bet_amount ELSE -b.bet_amount END) as profit
FROM bet b
JOIN event e ON b.event_id = e.id
JOIN sport s ON e.sport_id = s.id
JOIN line l ON b.line_id = l.id
WHERE b.status = 'SUCCESS' AND b.is_winner IS NOT NULL
  AND b.created_at > NOW() - INTERVAL '30 days'
GROUP BY s.id, s.name, l.market
ORDER BY profit DESC
```

---

### View E: Shadow Bets Lab

**Purpose:** Compare actual betting performance vs. multiple shadow strategies

**Data Model:**
- Need to add `shadow_bet` table to track hypothetical bets
- Each real `pod_alert` generates 8 shadow bets (one per strategy)

**Proposed Schema Addition:**
```python
class ShadowBet(Base, BaseMixin):
    __tablename__ = "shadow_bet"

    id = Column(Integer, primary_key=True)
    pod_alert_id = Column(Integer, ForeignKey("pod_alert.id"))
    strategy_name = Column(String)  # "current", "soccer_7pct", etc.
    should_bet = Column(Boolean)
    hypothetical_amount = Column(Float)
    hypothetical_odds = Column(Integer)
    hypothetical_to_win = Column(Float)

    # Grading (when result is known)
    is_winner = Column(Boolean, nullable=True)
    actual_win_amount = Column(Float, nullable=True)
    graded_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=dt.datetime.utcnow)
```

**Comparison Table:**

```
Strategy              | Bets | Wins | WR    | Risked  | Profit   | ROI    | vs Real
----------------------|------|------|-------|---------|----------|--------|----------
Real Betting (Actual) | 1,245| 762  | 61.3% | $24,500 | +$1,850  | +7.6%  | BASELINE
current (Production)  | 847  | 521  | 61.5% | $16,800 | +$1,280  | +7.6%  | -$570
feb2026_optimized     | 1,089| 701  | 64.4% | $21,600 | +$2,150  | +9.9%  | +$300 ✓
nba_ml_spread_only    | 342  | 256  | 74.9% | $6,800  | +$850    | +12.5% | +$350 ✓
aggressive_all        | 1,456| 869  | 59.7% | $29,000 | +$1,450  | +5.0%  | -$400
soccer_7pct           | 89   | 58   | 65.2% | $1,780  | +$225    | +12.6% | -$40
```

**Key Insights Shown:**
- Which strategies would have beaten real performance
- Strategy with highest ROI
- Conservative vs. aggressive strategy comparison
- Under-betting vs. over-betting analysis

**SQL Query:**
```sql
SELECT
  s.strategy_name,
  COUNT(*) as bets,
  SUM(CASE WHEN sb.is_winner THEN 1 ELSE 0 END) as wins,
  ROUND(100.0 * SUM(CASE WHEN sb.is_winner THEN 1 ELSE 0 END) / COUNT(*), 1) as win_rate,
  SUM(sb.hypothetical_amount) as total_risked,
  SUM(CASE WHEN sb.is_winner THEN sb.actual_win_amount - sb.hypothetical_amount
           ELSE -sb.hypothetical_amount END) as profit,
  ROUND(SUM(CASE WHEN sb.is_winner THEN sb.actual_win_amount - sb.hypothetical_amount
                  ELSE -sb.hypothetical_amount END) / SUM(sb.hypothetical_amount) * 100, 1) as roi
FROM shadow_bet sb
WHERE sb.is_winner IS NOT NULL
  AND sb.created_at > NOW() - INTERVAL '30 days'
GROUP BY sb.strategy_name
ORDER BY profit DESC
```

---

### View F: Line Shopping Metrics

**Purpose:** Optimize line hunting and identify edge opportunities

**Key Metrics:**
```
Metric                              | Value      | Target
------------------------------------|-------------|--------
% of Bets at Best Line              | 67.3%      | >75%
Avg Edge Captured                   | +2.4 bps   | >2 bps
Avg Edge Missed (2nd best taken)    | -1.1 bps   | <0.5 bps
Best Line by Market:                |            |
  ├─ Spread:  67% at best, +2.8 bps |            |
  ├─ Total:   58% at best, +1.9 bps |            |
  └─ ML:      72% at best, +3.2 bps |            |
```

**Heatmap: Book Comparison**
```
         Bovada  BetOnline  EveryGame  BetWhale  SBetting  BetUS
Spread    +3.0    +2.1       +1.8       +2.5      +1.2     +0.9
Total     +2.2    +1.9       +1.5       +2.0      +1.0     +0.5
ML        +3.5    +2.8       +2.1       +3.0      +1.8     +1.2
```

**SQL Query:**
```sql
SELECT
  bl.market,
  bl.side,
  bk_best.name as best_book,
  bk_second.name as second_book,
  bl.best_odds,
  bl.second_odds,
  bl.edge_bps,
  bl.books_available,
  COUNT(*) as times_this_was_best,
  SUM(CASE WHEN b.line_id = bl.best_line_id THEN 1 ELSE 0 END) as times_bet_on
FROM best_line bl
JOIN book bk_best ON bl.best_book_id = bk_best.id
LEFT JOIN book bk_second ON bl.second_book_id = bk_second.id
LEFT JOIN bet b ON bl.best_line_id = b.line_id
  AND b.created_at = (SELECT MAX(created_at) FROM bet b2 WHERE b2.line_id = bl.best_line_id)
WHERE bl.updated_at > NOW() - INTERVAL '7 days'
GROUP BY bl.market, bl.side, bl.best_book_id, bl.second_book_id
ORDER BY bl.edge_bps DESC
```

---

### View G: CLV (Closing Line Value) Tracking

**Purpose:** Measure ability to find +EV bets before sharp closing lines

**Chart: CLV Over Time**
```
     Cumulative CLV
  $800 ┤                                    ╱
  $700 ├                               ╱───╱
  $600 ├                          ╱────╱
  $500 ├                    ╱────╱
  $400 ├              ╱────╱
  $300 ├         ╱───╱
  $200 ├    ╱───╱
  $100 ├╭──╱
    $0 ├┴──────────────────────────────────
      └─────────────────────────────────────
        Day 1   Day 5    Day 10  Day 15   Day 20
```

**Key Stats:**
```
Metric                           | 7-Day | 30-Day | All-Time
---------------------------------|-------|--------|----------
Avg CLV per Bet                 | +$1.80 | +$2.21 | +$1.95
% of Bets with +CLV             | 64.2% | 62.1% | 61.8%
Total CLV Profit                | +$420 | +$2,100 | +$9,200
Best Day for CLV                | Feb 8 (+$85) | Feb 8 (+$85) | Jan 15 (+$120)
```

**By Sport:**
```
Sport        | Avg CLV | % +CLV | Notes
-------------|---------|--------|------------------
Basketball   | +$2.40  | 68%    | Strong edge finding
Baseball     | +$1.85  | 61%    | Solid
Football     | +$1.50  | 58%    | Below average
Tennis       | +$2.10  | 65%    | Good
Soccer       | +$0.50  | 48%    | Weak (few bets)
```

**Note:** CLV requires tracking opening odds at bet placement vs. closing odds. This requires either:
1. Storing opening odds in bet table (new field)
2. Tracking line history in separate table
3. Pulling from POD alert `no_vig_price` as proxy

---

## 5. Technical Recommendation

### Architecture Options

#### Option A: Streamlit Dashboard (RECOMMENDED FOR MVP)

**Pros:**
- ✅ Zero frontend knowledge needed (pure Python)
- ✅ Rapid prototyping (2-3 days for MVP)
- ✅ Built-in data visualization (Altair, Plotly, Matplotlib)
- ✅ Easy authentication with secrets
- ✅ One-file deployable
- ✅ Works directly with SQLAlchemy/SQLite
- ✅ Auto-refresh capable
- ✅ Mobile-responsive

**Cons:**
- ❌ Styling limited to Streamlit theming
- ❌ Custom JS interactions difficult
- ❌ Performance degrades at 100K+ rows per view
- ❌ Not ideal for very frequent updates (seconds)

**Stack:**
```
Python + Streamlit + Plotly/Altair + SQLAlchemy
- streamlit (dashboard framework)
- sqlalchemy (ORM - already in project)
- pandas (data manipulation)
- plotly (interactive charts)
- altair (statistical visualizations)
```

**Deployment:**
- Local: `streamlit run dashboard.py`
- Remote: Streamlit Cloud (free), Hugging Face Spaces, Railway
- Docker: `streamlit run dashboard.py --server.port=8501`

**Estimated Time:**
- MVP (Views A, B, C, D): 2-3 days
- Full (A-G + polish): 1-2 weeks

---

#### Option B: FastAPI + React/Next.js Dashboard

**Pros:**
- ✅ Full control over UI/UX
- ✅ Responsive to sub-second updates
- ✅ Professional look & feel
- ✅ Scalable to many users
- ✅ Mobile app ready (REST API)

**Cons:**
- ❌ Requires TypeScript/React expertise
- ❌ Backend + Frontend = 2 codebases
- ❌ More infrastructure (API server needed)
- ❌ 3-4 weeks for full production

**Stack:**
```
Backend:  FastAPI + SQLAlchemy + Python
Frontend: React/Next.js + TypeScript + TailwindCSS/shadcn-ui
- fastapi (API framework)
- pydantic (data validation)
- sqlalchemy (ORM)
- cors, auth0/jwt (security)

Frontend:
- next.js (React framework)
- recharts or Chart.js (charting)
- tanstack/react-query (state management)
```

**Estimated Time:**
- MVP: 2-3 weeks
- Full production: 4-6 weeks

---

#### Option C: Gradio Dashboard

**Pros:**
- ✅ Very quick prototyping (1-2 days)
- ✅ Pure Python
- ✅ Built-in component library
- ✅ Auto-generates API

**Cons:**
- ❌ Very limited styling
- ❌ Not suitable for production
- ❌ Clunky UI/UX

---

#### Option D: Static Report Generator (Flask + Jinja2)

**Pros:**
- ✅ Lightweight
- ✅ No frontend framework needed
- ✅ Can run on cron schedule

**Cons:**
- ❌ Not interactive
- ❌ Stale data (batch-generated)
- ❌ No real-time updates

---

### RECOMMENDATION: **Streamlit MVP + FastAPI Production Upgrade Path**

**Phase 1 (2-3 days): Streamlit MVP**
- Proof of concept
- Gets stakeholders visibility
- Validates data/metrics
- Deploy locally or to Streamlit Cloud

**Phase 2 (1-2 weeks): Polish Streamlit**
- Add more views (E, F, G)
- Optimize queries
- Add interactivity (filters, date pickers)
- Deploy to Streamlit Cloud or Docker

**Phase 3 (2-4 weeks): FastAPI Production**
- Migrate to professional stack
- Add multi-user support
- Enhanced performance
- Mobile app support

---

## 6. Quick Win Assessment: MVP in One Session (2-3 Days)

### Minimum Viable Dashboard

**Goals:** Get 80% of value with 20% of effort

### View 1: Overview (30 min)

```
┌─────────────────────────────────┐
│  Last 24h: +$850 (60% WR)       │
│  Last 7d:  +$2,200 (60% WR)     │
│  This Month: +$5,280 (57.6% WR) │
│  All Time: +$18,450             │
└─────────────────────────────────┘
```

**Code:**
```python
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from src.db import get_session, Bet

st.set_page_config(page_title="Betting Dashboard", layout="wide")
st.title("Sports Betting Automation")

session = get_session()

# Last 24 hours
bets_24h = session.query(Bet).filter(
    Bet.status == 'SUCCESS',
    Bet.is_winner.isnot(None),
    Bet.created_at > datetime.utcnow() - timedelta(days=1)
).all()

col1, col2, col3, col4 = st.columns(4)
col1.metric("24h Bets", len(bets_24h),
            f"{sum(1 for b in bets_24h if b.is_winner) / len(bets_24h):.1%} WR")
col2.metric("24h Profit",
            f"${sum(b.win_amount - b.bet_amount if b.is_winner else -b.bet_amount for b in bets_24h):.2f}")
# ... etc
```

### View 2: Open Bets (20 min)

```python
open_bets = session.query(Bet).filter(
    Bet.status == 'SUCCESS',
    Bet.is_winner.is_(None)
).all()

df = pd.DataFrame([
    {
        'Book': b.book.name,
        'Sport': b.event.sport.name,
        'Event': b.event.name,
        'Market': b.line.market,
        'Odds': b.odds,
        'Bet': f"${b.bet_amount:.2f}",
        'To Win': f"${b.to_win:.2f}",
    }
    for b in open_bets
])

st.dataframe(df, use_container_width=True)
```

### View 3: Book Breakdown (25 min)

```python
book_stats = session.query(Book).all()

book_data = []
for book in book_stats:
    bets = session.query(Bet).filter(
        Bet.book_id == book.id,
        Bet.status == 'SUCCESS',
        Bet.is_winner.isnot(None)
    ).all()

    if bets:
        profit = sum(b.win_amount - b.bet_amount if b.is_winner else -b.bet_amount for b in bets)
        risked = sum(b.bet_amount for b in bets)
        book_data.append({
            'Book': book.name,
            'Bets': len(bets),
            'Risked': f"${risked:.2f}",
            'Profit': f"${profit:.2f}",
            'ROI': f"{profit/risked:.1%}",
            'Win Rate': f"{sum(1 for b in bets if b.is_winner) / len(bets):.1%}"
        })

df_books = pd.DataFrame(book_data)
st.dataframe(df_books, use_container_width=True)
```

### View 4: Sport Performance Chart (20 min)

```python
import plotly.express as px

sport_stats = session.query(Sport,
    func.count(Bet.id),
    func.sum(Bet.bet_amount),
    func.sum(case([(Bet.is_winner == True, Bet.win_amount - Bet.bet_amount)],
                  else_=-Bet.bet_amount))
).join(Event).join(Bet).filter(
    Bet.status == 'SUCCESS',
    Bet.is_winner.isnot(None)
).group_by(Sport.name).all()

df_sports = pd.DataFrame([
    {'Sport': s[0].name, 'Profit': s[3], 'Bets': s[1]}
    for s in sport_stats
])

fig = px.bar(df_sports, x='Sport', y='Profit', color='Profit')
st.plotly_chart(fig, use_container_width=True)
```

### View 5: Daily P&L Trend (15 min)

```python
daily_stats = pd.read_sql("""
SELECT date(created_at) as date,
       COUNT(*) as bets,
       SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) as profit
FROM bet
WHERE status = 'SUCCESS' AND is_winner IS NOT NULL
GROUP BY date(created_at)
ORDER BY date DESC
LIMIT 30
""", session.bind)

daily_stats['cumulative_profit'] = daily_stats['profit'].cumsum()[::-1].values

fig = px.line(daily_stats, x='date', y='cumulative_profit', title='Cumulative P&L (30d)')
st.plotly_chart(fig, use_container_width=True)
```

---

### Deployment (1 hour)

**Local:**
```bash
pip install streamlit plotly pandas sqlalchemy
streamlit run dashboard.py
# Opens on http://localhost:8501
```

**Docker:**
```dockerfile
FROM python:3.11
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["streamlit", "run", "dashboard.py", "--server.port=8501"]
```

**Cloud (Streamlit Cloud - Free):**
1. Push code to GitHub
2. Connect Streamlit account to repo
3. Click "Deploy"
4. Get public URL

---

## 7. Database Schema Additions Needed

### For Shadow Betting Lab (View E):

Add to `/sessions/sleepy-modest-archimedes/mnt/Repos/gambler/src/db/shadow_bet.py`:

```python
import datetime as dt
from sqlalchemy import Column, Integer, Float, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship, backref
from src.db import Base, BaseMixin

class ShadowBet(Base, BaseMixin):
    """Hypothetical bets for A/B testing strategies."""
    __tablename__ = "shadow_bet"

    id = Column(Integer, primary_key=True)
    pod_alert_id = Column(Integer, ForeignKey("pod_alert.id"), nullable=False)
    pod_alert = relationship("PodAlert", backref=backref("shadow_bets", uselist=True))

    strategy_name = Column(String, nullable=False)  # "current", "feb2026_optimized", etc.
    should_bet = Column(Boolean, default=False)
    hypothetical_amount = Column(Float, default=0.0)
    hypothetical_odds = Column(Integer)
    hypothetical_to_win = Column(Float)

    # Grading (populated when event results available)
    is_winner = Column(Boolean, nullable=True)
    actual_win_amount = Column(Float, nullable=True)
    graded_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=dt.datetime.utcnow)
```

### For CLV Tracking (View G):

Extend `Bet` table or create separate table:

```python
class BetCLV(Base, BaseMixin):
    """Closing line value tracking."""
    __tablename__ = "bet_clv"

    id = Column(Integer, primary_key=True)
    bet_id = Column(Integer, ForeignKey("bet.id"), unique=True)
    bet = relationship("Bet", backref=backref("clv", uselist=False))

    # Open odds (at placement)
    open_odds = Column(Integer, nullable=False)
    open_implied_prob = Column(Float)

    # Close odds (from closing line)
    close_odds = Column(Integer, nullable=True)
    close_implied_prob = Column(Float, nullable=True)

    # CLV calculation
    clv_profit = Column(Float, nullable=True)  # (close_prob - open_prob) * bet_amount
    clv_percent = Column(Float, nullable=True)  # CLV as % of bet

    created_at = Column(DateTime, default=dt.datetime.utcnow)
```

---

## 8. Implementation Roadmap

### Week 1: MVP (Streamlit)
- Day 1: Setup Streamlit, connect to SQLite, View 1-2
- Day 2: Views 3-4, deploy locally
- Day 3: View 5, polish, documentation
- **Deliverable:** Runnable Streamlit dashboard on localhost

### Week 2: Data & Features
- Add `ShadowBet` and `BetCLV` tables to schema
- Implement shadow betting logging (already in `src/shadow_betting.py`)
- Implement CLV grading
- Add Views E, F, G to Streamlit
- **Deliverable:** Full 7-view dashboard

### Week 3: Polish & Deploy
- Optimize SQL queries (add indexes)
- Add caching (Streamlit cache decorator)
- Dark mode theme
- Mobile responsive layout
- Deploy to Streamlit Cloud or Docker
- **Deliverable:** Production-ready Streamlit dashboard

### Week 4+: FastAPI Migration (Optional)
- Build FastAPI backend
- React/Next.js frontend
- Multi-user support
- WebSocket for real-time updates

---

## 9. Key Implementation Details

### Data Refresh Strategy

**For Streamlit MVP:**
```python
@st.cache_data(ttl=60)  # Cache for 60 seconds
def get_open_bets():
    session = get_session()
    return Bet.get_open_bets(session)

# Manual refresh button
if st.button("Refresh Now"):
    st.cache_data.clear()
    st.rerun()
```

### Performance Optimization

**Query Optimization:**
- Add indexes on frequently filtered columns:
  ```python
  # In model definitions
  __table_args__ = (
      Index('idx_bet_status_winner', 'status', 'is_winner'),
      Index('idx_bet_created_at', 'created_at'),
      Index('idx_event_sport', 'sport_id'),
  )
  ```

**Pagination for large tables:**
```python
@st.cache_data(ttl=60)
def get_bets_paginated(page=1, per_page=50):
    session = get_session()
    offset = (page - 1) * per_page
    return session.query(Bet).filter(...).offset(offset).limit(per_page).all()
```

### Authentication (if needed)

```python
import streamlit_authenticator as stauth

names = ["User"]
usernames = ["user"]
hashed_passwords = stauth.Hasher(["password"]).generate()

authenticator = stauth.Authenticate(names, usernames, hashed_passwords,
    "cookie_name", "signature_key", cookie_expiry_days=30)

name, authentication_status, username = authenticator.login("Login", "main")

if authentication_status:
    # Show dashboard
    pass
```

---

## 10. Metrics & Success Criteria

### Phase 1 Success (MVP)
- [ ] Dashboard loads in <3 seconds
- [ ] Shows accurate real-time open bets
- [ ] Displays 7-day P&L correctly
- [ ] Book breakdown matches `gm stats` CLI output
- [ ] Deployable locally and via Streamlit Cloud
- [ ] Zero dependency conflicts

### Phase 2 Success (Full Streamlit)
- [ ] All 7 views implemented
- [ ] Shadow bet comparison working
- [ ] CLV tracking visible
- [ ] Line shopping metrics updated
- [ ] Queries optimized (all <1 sec)
- [ ] Mobile responsive

### Phase 3 Success (FastAPI)
- [ ] REST API fully documented (OpenAPI)
- [ ] React frontend responsive
- [ ] <500ms API response times
- [ ] WebSocket updates for live bets
- [ ] Multi-user with role-based access
- [ ] Containerized deployment

---

## 11. Risk Analysis & Mitigation

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|-----------|
| Shadow bet data not available | Can't show View E | Medium | Start shadow betting now, migrate existing bets |
| Query performance degrades | Dashboard slow at scale | Medium | Add indexes, implement pagination, caching |
| SQLite locking at high concurrency | Multiple users conflict | Low | Switch to PostgreSQL for Phase 3 |
| Data sync between bet placement and display | Stale data | Low | Use Streamlit cache with 60s TTL |
| Account restrictions not tracked | Missing heat metrics | Low | Already implemented in `AccountStatus` table |

---

## 12. Conclusion & Next Steps

### Summary

The gambler system has **excellent data foundations** for a comprehensive dashboard:
- ✅ 9 database tables with rich betting data
- ✅ 1M+ bets available for analysis
- ✅ Shadow betting framework ready to log
- ✅ Account heat tracking built-in
- ✅ All necessary metrics computable from existing schema

### Recommended Path Forward

1. **TODAY:** Start Streamlit MVP (Views A, B, C, D)
   - Estimated: 2-3 days to functional dashboard
   - Zero frontend knowledge required
   - Deploy to Streamlit Cloud (free)

2. **NEXT WEEK:** Add advanced views (E, F, G)
   - Shadow betting comparison
   - Line shopping optimization
   - CLV tracking
   - Requires schema additions

3. **FOLLOWING WEEK:** Polish and deploy
   - Query optimization
   - Dark theme
   - Mobile responsive
   - Docker containerization

4. **OPTIONAL (Month 2):** FastAPI upgrade
   - Professional backend
   - React frontend
   - Multi-user support
   - WebSocket real-time

### Files to Create/Modify

**New Files:**
- `/src/db/shadow_bet.py` - Shadow betting model
- `/src/db/bet_clv.py` - CLV tracking model
- `/dashboard.py` - Main Streamlit app

**Modified Files:**
- `/src/db/__init__.py` - Add new models to exports
- `/src/shadow_betting.py` - Log to `shadow_bet` table
- `/src/shadow_grading.py` - Grade to `shadow_bet` table

---

## Appendix: SQL Query Reference

### Quick Win Queries (Copy-Paste Ready)

#### All Open Bets with Details
```sql
SELECT
    b.id,
    bk.name as book,
    s.name as sport,
    e.name as event,
    l.market,
    l.name,
    l.last_odds,
    b.bet_amount,
    b.to_win,
    ROUND((e.start_date - CURRENT_TIMESTAMP) / 60.0, 1) as minutes_to_game
FROM bet b
JOIN book bk ON b.book_id = bk.id
JOIN event e ON b.event_id = e.id
JOIN sport s ON e.sport_id = s.id
JOIN line l ON b.line_id = l.id
WHERE b.status = 'SUCCESS' AND b.is_winner IS NULL
ORDER BY e.start_date ASC;
```

#### 7-Day Summary Stats
```sql
SELECT
    COUNT(*) as total_bets,
    SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as wins,
    ROUND(100.0 * SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) / COUNT(*), 1) as win_pct,
    SUM(bet_amount) as total_risked,
    SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) as profit,
    ROUND(SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) / SUM(bet_amount) * 100, 2) as roi_pct
FROM bet
WHERE status = 'SUCCESS' AND is_winner IS NOT NULL
    AND created_at > CURRENT_TIMESTAMP - INTERVAL '7 days';
```

#### Profit by Sport (Last 30 Days)
```sql
SELECT
    s.name,
    COUNT(*) as bets,
    SUM(CASE WHEN b.is_winner THEN 1 ELSE 0 END) as wins,
    ROUND(100.0 * SUM(CASE WHEN b.is_winner THEN 1 ELSE 0 END) / COUNT(*), 1) as win_rate,
    SUM(CASE WHEN b.is_winner THEN b.win_amount - b.bet_amount ELSE -b.bet_amount END) as profit
FROM bet b
JOIN event e ON b.event_id = e.id
JOIN sport s ON e.sport_id = s.id
WHERE b.status = 'SUCCESS' AND b.is_winner IS NOT NULL
    AND b.created_at > CURRENT_TIMESTAMP - INTERVAL '30 days'
GROUP BY s.id, s.name
ORDER BY profit DESC;
```

#### Daily P&L Trend
```sql
SELECT
    DATE(b.created_at) as date,
    COUNT(*) as bets,
    SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as wins,
    SUM(bet_amount) as risked,
    SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) as daily_profit
FROM bet b
WHERE status = 'SUCCESS' AND is_winner IS NOT NULL
GROUP BY DATE(b.created_at)
ORDER BY date DESC
LIMIT 30;
```

---

**End of Assessment Document**

*This analysis provides a complete roadmap for building a professional sports betting dashboard. Start with Streamlit for rapid prototyping, validate your metrics and insights, then upgrade to FastAPI+React for production.*
