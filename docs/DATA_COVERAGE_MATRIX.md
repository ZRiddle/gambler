# Data Coverage Matrix

This document maps all available data sources for the EVFrontRunner backtesting and ML pipeline, with coverage, cost, and prioritized recommendations.

---

## 1. Internal Data Sources

### 1A. bet.db -- Real Bets (bet table)

| Period | Bets | Graded (W/L/P) | Wagered | Notes |
|--------|------|-----------------|---------|-------|
| Jul 2024 | 459 | 459 (263W/196L) | $3,181 | Full season data |
| Aug 2024 | 771 | 771 (391W/380L) | $6,288 | Full season data |
| Sep 2024 | 1,809 | 1,809 (910W/899L) | $17,124 | Peak volume |
| Oct 2024 | 1,129 | 1,129 (549W/535L) | $9,613 | Partial month |
| **Nov 2024 - Jan 2026** | **0** | **0** | **$0** | **15-month gap** |
| Feb 2026 | 54 | 54 (22W/32L) | $349 | System restart |
| **Total** | **6,192** | **4,177 graded** | **$36,556** | |

Sports covered in graded bets: Basketball (NBA, NCAA, WNBA, international), Soccer, Baseball (MLB), Football (NFL, NCAAF), Hockey (NHL), Tennis, MMA.

### 1B. bet.db -- Shadow Bets (shadow_bet table)

**89,882 total shadow bets**, all from Feb 2026 (Feb 1-9).

| Sport | Total | Graded | Ungraded | Past Game Time (grade-able) |
|-------|-------|--------|----------|----------------------------|
| Soccer | 47,002 | 0 | 47,002 | ~42,899 |
| Basketball | 31,355 | 1,074 | 30,281 | ~29,419 |
| Tennis | 10,543 | 0 | 10,543 | ~8,130 |
| Volleyball | 630 | 0 | 630 | ~630 |
| Hockey | 269 | 4 | 265 | ~263 |
| Baseball | 48 | 0 | 48 | ~48 |
| Football | 20 | 0 | 20 | ~20 |
| Handball | 15 | 0 | 15 | ~15 |
| **Total** | **89,882** | **1,078** | **88,804** | **~81,424** |

**81,424 shadow bets have passed game start time and are theoretically grade-able.** Only 1,078 (1.2%) have been graded so far.

**Why most are not graded:** The `shadow_grading.py` module has several limitations:
1. **scores endpoint only goes back 3 days** (`daysFrom=3` default) -- bets older than 3 days cannot be fetched retroactively via the live scores endpoint
2. **Fuzzy team name matching fails often** -- the match function requires team names to appear in the event_name string, which breaks for abbreviations and non-English names
3. **No soccer coverage** -- `SPORT_KEY_MAP` has no soccer keys; `SOCCER_LEAGUE_MAP` exists but is never used in `run_grading_job()`
4. **No tennis/volleyball/handball coverage** -- Tennis has only Grand Slam keys; volleyball/handball have empty lists
5. **API rate limits** -- The Odds API free tier is 500 requests/month; each sport+league combo needs a separate scores call
6. **Exotic market types ignored** -- Set Spread, Set Total, Corners, Bookings markets have no grading logic

**Grade-able by standard markets (Basketball + Hockey + Football + Baseball with Spread/Total/ML):**

| Sport | Market | Ungraded Past |
|-------|--------|---------------|
| Basketball | Spread | 13,981 |
| Basketball | Total | 8,621 |
| Basketball | MoneyLine | 6,817 |
| Hockey | MoneyLine | 176 |
| Hockey | Total | 77 |
| Baseball | Spread | 39 |
| Football | Spread | 20 |
| Hockey | Spread | 10 |
| Baseball | MoneyLine | 9 |
| **Subtotal** | | **~29,750** |

The remaining ~51,674 ungraded-past bets are soccer (~42,899), tennis (~8,130), and niche sports -- these require either The Odds API scores endpoint for those sports or manual result lookups.

### 1C. bet.db -- POD Alerts (pod_alert table)

**423,665 total POD alerts** spanning Jul 2024 - Feb 2026 (with a gap Nov 2024 - Jan 2026, except a small batch in Jul 2025).

| Period | Soccer | Basketball | Baseball | Tennis | Football | Hockey | Volleyball | Other |
|--------|--------|------------|----------|--------|----------|--------|------------|-------|
| Jul 2024 | 50,396 | 9,250 | 7,513 | 5,665 | 150 | - | 645 | 852 |
| Aug 2024 | 66,724 | 4,156 | 8,426 | 6,248 | 654 | - | 828 | 1,474 |
| Sep 2024 | 101,373 | 10,411 | 12,853 | 7,395 | 3,941 | 1,144 | 1,137 | 1,250 |
| Oct 2024 | 59,670 | 12,866 | 1,685 | 4,533 | 1,395 | 843 | 1,246 | 584 |
| Jul 2025 | 1,013 | 226 | 40 | 689 | 21 | - | 12 | - |
| Feb 2026 | 22,029 | 9,956 | 21 | 3,728 | 5 | 338 | 273 | 7 |

**POD alert data contains:** alert timestamp, game start time, league, event name, market, outcome, points, no_vig_price, percent change, change_from/to odds, bet_limit, pod_event_id.

**Reconstruction potential:** POD alerts record the Pinnacle no-vig price and the odds movement (change_from/to). This is sufficient to reconstruct:
- What the sharp line was at alert time
- The magnitude of the odds move that triggered the alert
- The implied EV of the opportunity

However, POD alerts do **NOT** contain:
- Soft book odds at time of alert (would need The Odds API historical endpoint to cross-reference)
- Game results/scores (need external source)
- Whether the opportunity was actually +EV vs specific soft books

**Conclusion:** POD alerts are valuable for understanding alert volume, market distribution, and sharp line movement patterns, but cannot fully reconstruct backtestable opportunities without supplementary soft-book odds and game results.

---

## 2. External Data Sources

### 2A. The Odds API (api.the-odds-api.com/v4)

**Already integrated** in scripts/historical_backtest.py, scripts/backfill_clv.py, scripts/backtest_with_results.py, and src/shadow_grading.py.

**Historical data availability:** Snapshots from **June 6, 2020** to present:
- 2020-2022: 10-minute snapshot intervals
- Sep 2022+: 5-minute snapshot intervals
- May 2023+: Player props, alternate lines available

**Coverage -- 90+ sports including:**

| Category | Key Sports | API Keys |
|----------|-----------|----------|
| American Football | NFL, NCAAF, CFL, UFL | `americanfootball_nfl`, `americanfootball_ncaaf` |
| Basketball | NBA, NCAAB, WNBA, Euroleague, NBL | `basketball_nba`, `basketball_ncaab`, `basketball_wnba` |
| Baseball | MLB, KBO, NPB | `baseball_mlb` |
| Ice Hockey | NHL, AHL, SHL, Liiga | `icehockey_nhl` |
| Soccer | 40+ leagues | `soccer_epl`, `soccer_germany_bundesliga`, etc. |
| Tennis | ATP/WTA majors + masters | `tennis_atp_*`, `tennis_wta_*` |
| MMA | UFC/MMA | `mma_mixed_martial_arts` |
| Other | Cricket, Golf, Rugby, Boxing, Lacrosse | Various |

**Markets:** h2h (moneyline), spreads, totals, outrights, player props (limited).

**Bookmakers included:** Pinnacle, DraftKings, FanDuel, BetMGM, Bovada, BetOnline, BetUS, MyBookie, EveryGame, and 30+ more.

**Pricing and cost estimates:**

| Plan | Credits/Mo | Price | Historical Calls/Mo* |
|------|-----------|-------|---------------------|
| Free | 500 | $0 | ~16 (scores only) |
| 20K | 20,000 | $30/mo | ~666 |
| 100K | 100,000 | $59/mo | ~3,333 |
| 5M | 5,000,000 | $119/mo | ~166,666 |
| 15M | 15,000,000 | $249/mo | ~500,000 |

*Historical odds calls cost **10 credits per region per market**. Fetching h2h+spreads+totals for 1 region = 30 credits per snapshot.

**Cost to backfill the 15-month gap (Nov 2024 - Jan 2026):**
- For NBA alone: ~180 game days x 4 snapshots/day = 720 calls x 30 credits = 21,600 credits
- For NFL season: ~20 weeks x 4 snapshots/week = 80 calls x 30 credits = 2,400 credits
- Full 5-sport backfill: ~50,000-100,000 credits
- Recommended plan: **100K plan ($59/mo)** for moderate backfill, **5M plan ($119/mo)** for comprehensive backfill

### 2B. football-data.co.uk

**Already downloaded:** 5 CSV files for 2023-24 season in `historical_data/`.

| File | League | Rows | Season |
|------|--------|------|--------|
| E0.csv | England Premier League | 380 | 2023-24 |
| D1.csv | Germany Bundesliga | 306 | 2023-24 |
| F1.csv | France Ligue 1 | 306 | 2023-24 |
| I1.csv | Italy Serie A | 380 | 2023-24 |
| SP1.csv | Spain La Liga | 380 | 2023-24 |

**Key columns for our strategy (PSH/PSD/PSA = Pinnacle odds):**

| Column | Description | Available |
|--------|-------------|-----------|
| PSH, PSD, PSA | Pinnacle home/draw/away (pre-close) | Yes (pre-Jul 2025) |
| PSCH, PSCD, PSCA | Pinnacle closing odds | Yes (from 2019-20, pre-Jul 2025) |
| B365H, B365D, B365A | Bet365 odds | Yes |
| BWH, BWD, BWA | Betway odds | Yes |
| MaxH, MaxD, MaxA | Market max odds | Yes |
| AvgH, AvgD, AvgA | Market average odds | Yes |
| FTHG, FTAG, FTR | Full-time scores and result | Yes |
| AHh, B365AHH/PAHA | Asian handicap odds | Yes |
| B365>2.5, P>2.5 | Over/under 2.5 goals | Yes |

**IMPORTANT:** As of July 23, 2025, Pinnacle's public odds API became unreliable. Football-data.co.uk no longer includes Pinnacle odds for current seasons in average/max calculations. **Historical data (pre-Jul 2025) with Pinnacle odds is still valid and usable.**

**Total available data:**

| Coverage | European Main | European Extra | Total |
|----------|--------------|----------------|-------|
| Countries | 11 | 16 | 27 |
| Leagues | ~22 divisions | ~16 leagues | ~38 leagues |
| Seasons (results) | 1993-94 to present | 2012+ | Up to 31 years |
| Seasons (odds) | 2000-01 to present | 2012+ | Up to 25 years |
| Pinnacle odds | ~2005 to Jul 2025 | Limited | ~20 years |

**European main leagues:** England (4 tiers), Scotland, Germany (2), Italy (2), Spain (2), France (2), Netherlands, Belgium, Portugal, Turkey, Greece.

**Extra leagues:** Argentina, Austria, Brazil, China, Denmark, Finland, Ireland, Japan, Mexico, Norway, Poland, Romania, Russia, Sweden, Switzerland, USA (MLS).

**Can we simulate sharp-vs-soft strategy?** Yes, with limitations:
- Pinnacle (PSH/PSD/PSA) serves as the sharp reference line
- Bet365, Betway, and market average serve as soft-book proxies
- Only 1x2 (moneyline), Asian handicap, and over/under 2.5 markets available (no player props, no point spreads)
- Soccer-only -- no coverage of NBA, NFL, MLB, NHL

### 2C. GitHub -- pinnacle.data (R Package)

**Source:** github.com/marcoblume/pinnacle.data

Contains Pinnacle line data for MLB 2016 season and US Election 2016. Limited utility -- only one sport/season and in R format. Not recommended as a primary source.

### 2D. GitHub -- soccer-bookmaker-odds

**Source:** github.com/iredchuk/soccer-bookmaker-odds

Historical European soccer odds from 2005-2019 in JSON/CSV. Overlaps with football-data.co.uk and adds no new coverage. Not recommended.

### 2E. OddsPortal (via oddor R package)

**Source:** oddsportal.com (scraped via github.com/ikashnitsky/oddor)

Comprehensive historical odds for multiple sports. However, scraping is against ToS and data quality is inconsistent. Not recommended for production use.

### 2F. SportsGameOdds API

**Pricing:** From $99/month. Covers US sports with historical data. More expensive than The Odds API for equivalent coverage. Consider only if The Odds API proves insufficient.

---

## 3. Coverage Matrix: Sport x League x Timeframe x Source

### US Major Sports

| Sport | League | Jul-Oct 2024 | Nov 24 - Jan 26 (gap) | Feb 2026 | Source |
|-------|--------|-------------|----------------------|----------|--------|
| Basketball | NBA | bet.db (real bets + POD) | The Odds API (backfill needed) | shadow_bet + POD | The Odds API |
| Basketball | NCAA | bet.db (real bets + POD) | The Odds API (backfill needed) | shadow_bet + POD | The Odds API |
| Basketball | WNBA | bet.db (POD only) | The Odds API (offseason) | -- | The Odds API |
| Football | NFL | bet.db (POD) | The Odds API (backfill needed) | -- (offseason) | The Odds API |
| Football | NCAAF | bet.db (POD) | The Odds API (backfill needed) | -- | The Odds API |
| Baseball | MLB | bet.db (real bets + POD) | The Odds API (offseason, then backfill) | -- (offseason) | The Odds API |
| Hockey | NHL | bet.db (POD, from Sep) | The Odds API (backfill needed) | shadow_bet + POD | The Odds API |

### European Soccer

| League | Jul-Oct 2024 | Nov 24 - Jan 26 (gap) | Feb 2026 | Historical (pre-2024) | Source |
|--------|-------------|----------------------|----------|----------------------|--------|
| EPL | POD alerts | The Odds API OR football-data | shadow_bet + POD | football-data (2000+) | Both |
| Bundesliga | POD alerts | The Odds API OR football-data | shadow_bet + POD | football-data (2000+) | Both |
| La Liga | POD alerts | The Odds API OR football-data | shadow_bet + POD | football-data (2000+) | Both |
| Serie A | POD alerts | The Odds API OR football-data | shadow_bet + POD | football-data (2000+) | Both |
| Ligue 1 | POD alerts | The Odds API OR football-data | shadow_bet + POD | football-data (2000+) | Both |

### Other Sports

| Sport | League | Coverage | Source |
|-------|--------|----------|--------|
| Tennis | ATP/WTA | POD alerts (all periods), shadow_bet (Feb 2026) | The Odds API (majors only) |
| MMA | UFC | POD alerts (Jul-Oct 2024) | The Odds API |
| Volleyball | Various | POD alerts + shadow_bet | No grading source |
| Handball | Various | POD alerts + shadow_bet | No grading source |

---

## 4. Shadow Bet Grading Assessment

### Summary

| Category | Count | % of Total | Grade-able? |
|----------|-------|-----------|-------------|
| Already graded | 1,078 | 1.2% | Done |
| Future/live games | 7,380 | 8.2% | Wait for completion |
| Past, standard markets, covered sports | ~29,750 | 33.1% | Yes -- via The Odds API scores |
| Past, soccer (all leagues) | ~42,899 | 47.7% | Partially -- major leagues via The Odds API |
| Past, tennis | ~8,130 | 9.0% | Partially -- majors only via The Odds API |
| Past, other (volleyball, handball) | ~645 | 0.7% | No API coverage |

### Immediate grading potential (with The Odds API scores endpoint):

**Tier 1 -- High confidence grading (~25,000 bets):**
- NBA (7,835 ungraded) -- `basketball_nba` scores endpoint
- NCAA Basketball (9,400) -- `basketball_ncaab` scores endpoint
- Hockey NHL (263) -- `icehockey_nhl` scores endpoint

**Tier 2 -- Moderate confidence (~15,000 bets):**
- Major soccer leagues: EPL, Bundesliga, La Liga, Serie A, Ligue 1, plus Turkish, Dutch, French cups
- Requires mapping the 100+ soccer leagues in shadow_bet to The Odds API sport keys

**Tier 3 -- Difficult/impossible (~40,000 bets):**
- Minor soccer leagues (Saudi, UAE, Romania, Egypt, youth/reserve leagues)
- International basketball (CBA, FIBA, NBL, Euroleague)
- Tennis (ITF, lower-tier tournaments)
- Volleyball, handball

### API cost for grading shadow bets:

The scores endpoint costs 1 credit per call. Each call returns scores for one sport going back N days.

- NBA + NCAA + NHL scores: ~3 calls/day x 9 days = ~27 credits
- Major soccer (10 leagues): ~10 calls x 3 = ~30 credits
- **Total: ~60-100 credits from the free tier (500/month)** -- easily achievable

---

## 5. Cost/Rate-Limit Estimates for The Odds API Historical Pulls

### Grading shadow bets (scores endpoint only): ~60-100 credits

### Historical backfill for 15-month gap:

| Scenario | Sports | Snapshots | Credits | Plan Needed | Cost |
|----------|--------|-----------|---------|-------------|------|
| Minimal (NBA only) | 1 | 720 | ~21,600 | 100K ($59) | $59 |
| Core US (NBA+NFL+NHL+MLB) | 4 | 2,000 | ~60,000 | 100K ($59) | $59 |
| Full US + Major Soccer | 9 | 4,000 | ~120,000 | 5M ($119) | $119 |
| Comprehensive (all sports) | 15+ | 8,000 | ~240,000 | 5M ($119) | $119 |

### Football-data.co.uk historical download: FREE

All CSV files are free to download. Could acquire 20+ years of European soccer odds data at no cost.

---

## 6. Prioritized Recommendations

### Priority 1: Grade existing shadow bets (cost: FREE)
- Fix `shadow_grading.py` to use the scores endpoint for NBA and NCAA (currently 17,235 grade-able basketball bets)
- Fix the soccer league mapping bug (SOCCER_LEAGUE_MAP exists but is never used in grading)
- Increase `days_back` parameter beyond 3 (current bets span Feb 1-9)
- **Expected yield: ~25,000+ graded shadow bets at zero API cost**

### Priority 2: Download full football-data.co.uk archive (cost: FREE)
- Download all 11 European main leagues, all available seasons (2000-2025)
- Download 16 extra leagues from 2012+
- This gives ~20 years of sharp (Pinnacle) vs soft (Bet365, market avg) odds for soccer
- **Expected yield: ~100,000+ match records with multi-bookmaker odds and results**

### Priority 3: Backfill CLV for existing real bets (cost: $59/month)
- Use The Odds API historical endpoint to fetch closing odds for the 4,177 graded real bets
- The `backfill_clv.py` script is already built for this
- **Expected yield: CLV data for all historical bets, enabling CLV-based ML features**

### Priority 4: Fill the 15-month gap with historical odds (cost: $59-119/month)
- NBA and NFL seasons during Nov 2024 - Jan 2026
- Cross-reference with POD alerts to reconstruct what opportunities existed
- **Expected yield: Thousands of reconstructed +EV opportunities for backtesting**

### Priority 5: Reconstruct opportunities from POD alerts (cost: $119/month)
- Use 423K POD alerts as the "signal" source
- Fetch The Odds API historical snapshots at each alert timestamp to get soft-book odds
- Grade with scores/results
- **This is the highest-value data but most API-intensive approach**

---

## 7. Data Quality Notes

- **POD alert timestamps are stored as Unix epoch but `created_at` query returns epoch-relative dates** (1970-01-01), suggesting the timestamp column uses milliseconds while created_at is a datetime string
- **Team name normalization is fragile** -- `backfill_clv.py` and `shadow_grading.py` both have basic normalization that misses many international team names
- **The 15-month gap (Nov 2024 - Jan 2026) represents the biggest data hole** -- during this period the system generated no bets, no shadow bets, and only ~2,000 POD alerts (a tiny Jul 2025 batch)
- **Pinnacle odds on football-data.co.uk became unreliable after Jul 23, 2025** -- historical data before that date is still valid
- **Soccer dominates shadow bets (52%) but has 0% grading** -- this is the single biggest improvement area
