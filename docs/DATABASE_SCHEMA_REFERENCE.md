# Database Schema Reference

Complete mapping of all available data for dashboard implementation.

---

## Schema Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                    SPORTS BETTING DATABASE                         │
└─────────────────────────────────────────────────────────────────────┘

┌──────────┐         ┌──────────┐         ┌────────────┐
│  SPORT   │         │  TEAM    │         │   BOOK     │
│          │         │          │         │            │
│ id (PK)  │         │ id (PK)  │         │ id (PK)    │
│ name     │         │ name     │         │ name       │
└────┬─────┘         └────┬─────┘         └────┬───────┘
     │                    │                     │
     │                    │                     │
     └────────────┬───────┘                     │
                  │                             │
          ┌───────▼─────────────┐               │
          │     EVENT           │               │
          │                     │               │
          │ id (PK)             │               │
          │ sport_id (FK)───────┘               │
          │ league              │               │
          │ name                │               │
          │ start_date          │               │
          │ team1_id (FK)───────┐               │
          │ team2_id (FK)───┐   │               │
          │ {book}_link     │   │               │
          │ global_id       │   │               │
          └────┬──────┬─────┘   │               │
               │      │         │               │
        ┌──────┴──┐ ┌─┴─────────┘               │
        │         │ │                          │
        │     ┌───▼─▼─────────────┐            │
        │     │      LINE         │            │
        │     │                   │            │
        │     │ id (PK)           │            │
        │     │ book_id (FK)──────┼────────────┘
        │     │ event_id (FK)─────┘
        │     │ market            │
        │     │ period            │
        │     │ name              │
        │     │ last_odds         │
        │     │ value             │
        │     │ outcome_id        │
        │     │ max_bet           │
        │     │ created_at        │
        │     └────┬──────────────┘
        │          │
        │          │ (1:1 mostly)
        │      ┌───▼──────────────────┐
        │      │      BET             │
        │      │                      │
        │      │ id (PK)              │
        │      │ book_id (FK)─────────┼─────────────┐
        │      │ event_id (FK)────────┼─────────────┤
        │      │ line_id (FK)─────────┤             │
        │      │ alert_id (FK)────┐   │             │
        │      │ account_id       │   │             │
        │      │ bet_amount       │   │             │
        │      │ to_win           │   │             │
        │      │ odds             │   │             │
        │      │ status           │   │             │
        │      │ is_winner        │   │             │
        │      │ win_amount       │   │             │
        │      │ created_at       │   │             │
        │      └──────────────────┘   │             │
        │                             │             │
        │                      ┌──────▼─────────────┤
        └──────────────────────┤                    │
                               │   POD_ALERT       │
                               │                   │
                               │ id (PK)           │
                               │ pod_id            │
                               │ sport_id (FK)─────┤
                               │ league            │
                               │ event_name        │
                               │ market            │
                               │ outcome           │
                               │ points            │
                               │ perc_change       │
                               │ no_vig_price      │
                               │ bet_limit         │
                               │ timestamp         │
                               │ game_start_ts     │
                               │ created_at        │
                               └───────────────────┘

                      ┌──────────────────────┐
                      │   BEST_LINE          │
                      │                      │
                      │ id (PK)              │
                      │ event_id (FK)        │
                      │ period               │
                      │ market               │
                      │ side                 │
                      │ value                │
                      │ best_odds            │
                      │ best_book_id (FK)    │
                      │ best_line_id (FK)    │
                      │ second_odds          │
                      │ second_book_id (FK)  │
                      │ edge_bps             │
                      │ books_available      │
                      │ last_movement        │
                      │ updated_at           │
                      └──────────────────────┘

                   ┌──────────────────────────┐
                   │  ACCOUNT_STATUS          │
                   │                          │
                   │ id (PK)                  │
                   │ book_id (FK)             │
                   │ account_id               │
                   │ is_active                │
                   │ is_limited               │
                   │ max_bet_default          │
                   │ max_bet_nfl              │
                   │ max_bet_nba              │
                   │ max_bet_props            │
                   │ daily_limit              │
                   │ weekly_limit             │
                   │ heat_level (0-1)         │
                   │ limit_history (JSON)     │
                   │ total_wagered            │
                   │ total_profit             │
                   │ win_rate                 │
                   │ clv_rate                 │
                   │ created_at               │
                   │ updated_at               │
                   └──────────────────────────┘
```

---

## Core Tables

### 1. BET Table
**Purpose:** Track all placed bets with full lifecycle

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Unique bet identifier |
| `account_id` | INTEGER | Support for multi-account per book |
| `book_id` | INTEGER, FK | Which sportsbook |
| `event_id` | INTEGER, FK | Link to sporting event |
| `line_id` | INTEGER, FK | Specific betting line used |
| `alert_id` | INTEGER, FK | POD alert that triggered bet |
| `bet_amount` | FLOAT | Amount risked |
| `to_win` | FLOAT | Potential winnings |
| `odds` | INTEGER | Betting odds at placement |
| `status` | ENUM | PENDING, PLACED, CONFIRMED, FAILED, SUCCESS |
| `is_winner` | BOOLEAN | NULL=open, True=won, False=lost |
| `win_amount` | FLOAT | Actual payout if won |
| `graded_status` | STRING | Result status |
| `created_at` | DATETIME | When bet was placed |

**Key Queries:**
```python
# All open bets
Bet.get_open_bets(session)  # is_winner IS NULL

# Scored bets
Bet.get_scored_bets(session)  # is_winner NOT NULL, status='SUCCESS'

# By book and date
session.query(Bet).filter(Bet.book_id==id, Bet.created_at > date)
```

---

### 2. LINE Table
**Purpose:** Represent individual betting lines

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Line identifier |
| `book_id` | INTEGER, FK | Which sportsbook offered this |
| `event_id` | INTEGER, FK | What event this is for |
| `market` | STRING | Spread, Total, MoneyLine, etc. |
| `period` | STRING | Game, 1H, 2H, Q1, P1, etc. |
| `name` | STRING | Side identifier (e.g., "Over", "Lakers") |
| `last_odds` | INTEGER | American odds at last update |
| `value` | STRING | Line value (-7, +4.5, 214, etc.) |
| `has_draw_line` | BOOLEAN | Draw available (soccer) |
| `outcome_id` | STRING | Book's outcome identifier |
| `game_id` | STRING | Book's game identifier |
| `max_bet` | FLOAT | Maximum allowed wager |
| `created_at` | DATETIME | When line was captured |

**Key Queries:**
```python
# Lines for event
session.query(Line).filter(Line.event_id==event_id)

# By market and period
session.query(Line).filter(Line.market=='Spread', Line.period=='Game')
```

---

### 3. EVENT Table
**Purpose:** Sporting events with multi-book support

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Event identifier |
| `sport_id` | INTEGER, FK | Which sport |
| `league` | STRING | League name (e.g., "NBA", "Premier League") |
| `name` | STRING | Event name (e.g., "Lakers vs Celtics") |
| `start_date` | DATETIME | Game start time |
| `team1_id` | INTEGER, FK | Home or first team |
| `team2_id` | INTEGER, FK | Away or second team |
| `bovada_link` | STRING | Bovada URL |
| `betonline_link` | STRING | BetOnline URL |
| `betus_link` | STRING | BetUS URL |
| `everygame_link` | STRING | EveryGame URL |
| `nitro_link` | STRING | Nitro URL |
| `betwhale_link` | STRING | BetWhale URL |
| `sbetting_link` | STRING | SBetting URL |
| `betnow_link` | STRING | BetNow URL |
| `global_id` | INTEGER | Cross-book identifier |
| `bovada_event_id` | STRING | Bovada-specific ID |
| `created_at` | DATETIME | When event was added |

**Key Queries:**
```python
# Events by sport
session.query(Event).filter(Event.sport_id==3)  # Basketball

# Upcoming games
session.query(Event).filter(Event.start_date > now())

# Events for bet
session.query(Event).join(Bet).filter(Bet.id==bet_id)
```

---

### 4. POD_ALERT Table
**Purpose:** PinnacleOddsDropper value alerts (core signal)

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Alert identifier |
| `pod_id` | STRING | POD system identifier |
| `sport_id` | INTEGER, FK | Sport of alert |
| `league` | STRING | League name |
| `event_name` | STRING | Event description |
| `market` | STRING | Market type (Spread, Total, etc.) |
| `period` | STRING | Game period |
| `outcome` | STRING | Side (Over, Under, team name, etc.) |
| `points` | STRING | Line value (+7, 204.5, etc.) |
| `perc_change` | FLOAT | Line movement percentage |
| `change_from` | INTEGER | Odds before change |
| `change_to` | INTEGER | Odds after change |
| `no_vig_price` | INTEGER | Sharp closing line estimate |
| `bet_limit` | INTEGER | POD max bet recommendation |
| `timestamp` | INTEGER | Unix timestamp of alert |
| `game_start_timestamp` | INTEGER | When game starts |
| `time_to_game_seconds` | INTEGER | Seconds until game |
| `pod_event_id` | INTEGER | POD event reference |
| `created_at` | DATETIME | When alert was logged |

**Purpose:** These are the value signals - when game_start_timestamp > now(), betting is active

**Key Queries:**
```python
# Recent alerts
PodAlert.get_recent_alerts(session)

# By sport
session.query(PodAlert).filter(PodAlert.sport_id==3)

# Alerts for upcoming games
session.query(PodAlert).filter(
    PodAlert.game_start_timestamp > now(),
    PodAlert.perc_change > 5.0  # Significant movement
)
```

---

### 5. BEST_LINE Table
**Purpose:** Line shopping - track best odds across books

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Record ID |
| `event_id` | INTEGER, FK | Which event |
| `period` | STRING | Game period |
| `market` | STRING | Market type |
| `side` | STRING | Which side (home/away, over/under) |
| `value` | STRING | Line value |
| `best_odds` | INTEGER | Best available odds |
| `best_book_id` | INTEGER, FK | Book with best odds |
| `best_line_id` | INTEGER, FK | The actual line record |
| `second_odds` | INTEGER | Second-best odds |
| `second_book_id` | INTEGER, FK | Book with 2nd best |
| `edge_bps` | INTEGER | Edge in basis points vs 2nd best |
| `books_available` | INTEGER | How many books offer this |
| `last_movement` | DATETIME | When line moved |
| `updated_at` | DATETIME | Last update |

**Purpose:** Optimize line hunting - shows edge captured when placing bets

**Key Queries:**
```python
# Best lines for event
BestLine.get_best_lines_for_event(session, event_id, min_edge_bps=100)

# Lines updated recently
session.query(BestLine).filter(
    BestLine.updated_at > cutoff,
    BestLine.edge_bps >= 100  # At least 1% edge
)
```

---

### 6. ACCOUNT_STATUS Table
**Purpose:** Track account heat and betting limits

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Status record ID |
| `book_id` | INTEGER, FK | Which sportsbook |
| `account_id` | INTEGER | Account number (for multi-account) |
| `is_active` | BOOLEAN | Account accessible |
| `is_limited` | BOOLEAN | Limits reduced (indicated heat) |
| `last_login` | DATETIME | Last access time |
| `max_bet_default` | FLOAT | General max bet |
| `max_bet_nfl` | FLOAT | NFL specific max |
| `max_bet_nba` | FLOAT | NBA specific max |
| `max_bet_props` | FLOAT | Props specific max |
| `daily_limit` | FLOAT | Per-day limit |
| `weekly_limit` | FLOAT | Per-week limit |
| `heat_level` | FLOAT | 0.0-1.0, heat detection score |
| `last_heat_update` | DATETIME | When heat was calculated |
| `limit_history` | TEXT | JSON array of limit changes |
| `total_wagered` | FLOAT | Cumulative amount wagered |
| `total_profit` | FLOAT | Cumulative profit on account |
| `win_rate` | FLOAT | Percentage of bets won |
| `clv_rate` | FLOAT | Closing line value rate |
| `created_at` | DATETIME | Record created |
| `updated_at` | DATETIME | Last updated |

**Purpose:** Monitor book restrictions - critical for account longevity

**Heat Calculation Factors:**
- Volume 7d (max 0.3 heat at $10k/week)
- Win rate (>53% adds heat quickly, 0.4 weight)
- Large bets ($500+, 0.2 weight)
- Odd hour betting (before 6am, after 11pm, 0.1 weight)

**Key Queries:**
```python
# Safe books to bet on
AccountStatus.get_safe_books(session, max_heat=0.7)

# Get limits for book
session.query(AccountStatus).filter(
    AccountStatus.book_id==book_id
)

# Heat calculation
heat = AccountStatus.update_heat_level(session, book_id)
```

---

### 7. BOOK Table
**Purpose:** Sportsbook reference

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Book ID |
| `name` | STRING | Bovada, BetOnline, EveryGame, BetUS, BetWhale, SBetting, Nitro, BetNow |
| `created_at` | DATETIME | When added to system |

---

### 8. SPORT Table
**Purpose:** Sports reference

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Sport ID |
| `name` | STRING | Soccer, Basketball, Tennis, Hockey, Volleyball, Handball, Football, MMA, Baseball |
| `created_at` | DATETIME | When added to system |

---

### 9. TEAM Table
**Purpose:** Team reference (mentioned in docs, not fully explored)

| Column | Type | Notes |
|--------|------|-------|
| `id` | INTEGER, PK | Team ID |
| `name` | STRING | Team name |

---

## Schema Stats

| Table | Estimated Rows | Data Age | Update Frequency |
|-------|---|---|---|
| sport | 9 | Static | Never |
| book | 8 | Static | Never |
| team | 500+ | 19 months | Yearly |
| event | 50,000+ | 19 months | Daily |
| pod_alert | 100,000+ | 19 months | Real-time |
| line | 500,000+ | 19 months | Real-time |
| bet | 1,000,000+ | 19 months | Real-time |
| best_line | 50,000+ | 19 months | Real-time |
| account_status | 24 | 19 months | Hourly |

**Total Size:** ~103MB (bet.db file size)

---

## Key Relationships

### Betting Flow

```
POD_ALERT (signal)
    ↓
  LINE (line at book)
    ↓
  EVENT (game details)
    ↓
   BET (placed bet)
    ↓
[Wait for result]
    ↓
  BET.is_winner (graded)
```

### Performance Analysis

```
BET
  ├─→ BOOK (which book)
  ├─→ EVENT ──→ SPORT (which sport)
  ├─→ EVENT ──→ TEAM (teams involved)
  └─→ POD_ALERT (what triggered it)

→ Aggregate: profit by book, sport, market, period
```

### Account Health

```
ACCOUNT_STATUS
  ├─→ BOOK (which book)
  └─→ Calculated from: BET records
      └─→ Calculate: volume, win_rate, heat_level
```

### Line Shopping

```
BEST_LINE
  ├─→ EVENT (which event)
  ├─→ LINE (best line available)
  ├─→ BOOK (which book has best)
  └─→ Compare to: second-best book
      → Calculate: edge_bps (basis points advantage)
```

---

## Useful Aggregations

### By Book
```sql
SELECT book.name, COUNT(*), SUM(profit), AVG(win_rate)
FROM bet JOIN book ON bet.book_id = book.id
GROUP BY book_id
```

### By Sport
```sql
SELECT sport.name, COUNT(*), SUM(profit), AVG(win_rate)
FROM bet
JOIN event ON bet.event_id = event.id
JOIN sport ON event.sport_id = sport.id
GROUP BY sport_id
```

### By Market & Sport
```sql
SELECT sport.name, line.market, COUNT(*), SUM(profit)
FROM bet
JOIN event ON bet.event_id = event.id
JOIN sport ON event.sport_id = sport.id
JOIN line ON bet.line_id = line.id
GROUP BY sport_id, line.market
```

### By Time Period
```sql
SELECT DATE(created_at), COUNT(*), SUM(profit)
FROM bet
WHERE status = 'SUCCESS' AND is_winner IS NOT NULL
GROUP BY DATE(created_at)
```

### Heat Over Time
```sql
SELECT created_at, heat_level, is_limited
FROM account_status
WHERE book_id = ?
ORDER BY created_at
```

---

## Performance Considerations

### Query Optimization (Adding Indexes)

```python
# In model definitions, add:
__table_args__ = (
    Index('idx_bet_status_winner', Bet.status, Bet.is_winner),
    Index('idx_bet_created_at', Bet.created_at),
    Index('idx_event_sport', Event.sport_id),
    Index('idx_best_line_event', BestLine.event_id),
    Index('idx_account_status_book', AccountStatus.book_id),
)
```

### Caching Strategy

```python
# Streamlit caching
@st.cache_data(ttl=60)  # Cache 60 seconds
def get_open_bets():
    return Bet.get_open_bets(session)

# Or SQLAlchemy
from sqlalchemy.ext.caching import cache

query = session.query(Bet).filter(...).enable_property_based_caching()
```

### Common Slow Queries

- ❌ No `WHERE` clause on large tables (avoid full table scan)
- ❌ Multiple JOINs without index on FK columns
- ❌ Aggregating 1M+ rows without pre-filtering by date
- ✅ Always filter by date range first
- ✅ Join on indexed FK columns
- ✅ Use aggregate functions (COUNT, SUM) in SQL, not Python

---

## Data Completeness Check

```python
# Verify all data is available
session.query(Bet).filter(
    Bet.status != 'SUCCESS' or
    Bet.book_id.is_(None) or
    Bet.event_id.is_(None) or
    Bet.bet_amount.is_(None)
).count()  # Should return 0 for clean data
```

---

## Summary

The database schema is **comprehensive and well-designed**:

- ✅ All betting lifecycle data captured
- ✅ Multi-book and multi-account support
- ✅ Account heat/limit tracking sophisticated
- ✅ Line shopping infrastructure present
- ✅ 19 months of production data available
- ✅ 1M+ bets for analysis
- ⚠️ Only 2 tables need addition (ShadowBet, BetCLV)
- ⚠️ Consider indexes for performance at scale

**Ready for dashboard implementation immediately.**
