#!/usr/bin/env python3
"""Ingest football-data.co.uk CSV files into the unified historical schema.

Parses CSV format, maps bookmaker columns to our book IDs, generates
synthetic opportunities where soft book odds diverge from Pinnacle,
and stores game results for grading.

Usage:
    poetry run python -m src.data.ingest_football_data [--dir historical_data/] [--dry-run]
"""

import argparse
import csv
import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "bet.db")

# CSV column mappings
# Full-time results
RESULT_COLS = {"FTHG": "home_goals", "FTAG": "away_goals", "FTR": "result"}
# Half-time results
HT_COLS = {"HTHG": "ht_home_goals", "HTAG": "ht_away_goals", "HTR": "ht_result"}

# Bookmaker odds columns: {csv_prefix: (display_name, odds_api_key)}
# H = Home, D = Draw, A = Away
BOOKMAKER_MAP = {
    "PS": ("Pinnacle", "pinnacle"),
    "B365": ("Bet365", "bet365"),
    "BW": ("Betway", "betway"),
    "IW": ("Interwetten", "interwetten"),
    "WH": ("William Hill", "williamhill"),
    "VC": ("Bet Victor", "betvictor"),
}

# Closing odds columns (prefix + "C")
CLOSING_BOOKMAKER_MAP = {
    "PSC": ("Pinnacle Close", "pinnacle"),
    "B365C": ("Bet365 Close", "bet365"),
    "BWC": ("Betway Close", "betway"),
    "IWC": ("Interwetten Close", "interwetten"),
    "PSC": ("Pinnacle Close", "pinnacle"),
    "WHC": ("William Hill Close", "williamhill"),
    "VCC": ("Bet Victor Close", "betvictor"),
}

# League code -> (league name, Odds API sport key)
LEAGUE_MAP = {
    "E0": ("England Premier League", "soccer_epl"),
    "E1": ("England Championship", "soccer_england_championship"),
    "E2": ("England League One", "soccer_england_league1"),
    "E3": ("England League Two", "soccer_england_league2"),
    "SC0": ("Scotland Premiership", "soccer_scotland_premiership"),
    "D1": ("Germany Bundesliga", "soccer_germany_bundesliga"),
    "D2": ("Germany 2. Bundesliga", "soccer_germany_bundesliga2"),
    "I1": ("Italy Serie A", "soccer_italy_serie_a"),
    "I2": ("Italy Serie B", "soccer_italy_serie_b"),
    "SP1": ("Spain La Liga", "soccer_spain_la_liga"),
    "SP2": ("Spain Segunda Division", "soccer_spain_segunda_division"),
    "F1": ("France Ligue 1", "soccer_france_ligue_one"),
    "F2": ("France Ligue 2", "soccer_france_ligue_two"),
    "N1": ("Netherlands Eredivisie", "soccer_netherlands_eredivisie"),
    "B1": ("Belgium First Division A", "soccer_belgium_first_div"),
    "P1": ("Portugal Primeira Liga", "soccer_portugal_primeira_liga"),
    "T1": ("Turkey Super Lig", "soccer_turkey_super_league"),
    "G1": ("Greece Super League", "soccer_greece_super_league"),
}

# Extra leagues
EXTRA_LEAGUE_MAP = {
    "ARG": ("Argentina Primera Division", "soccer_argentina_primera_division"),
    "AUT": ("Austria Bundesliga", "soccer_austria_bundesliga"),
    "BRA": ("Brazil Serie A", "soccer_brazil_campeonato"),
    "CHN": ("China Super League", "soccer_china_superleague"),
    "DNK": ("Denmark Superliga", "soccer_denmark_superliga"),
    "FIN": ("Finland Veikkausliiga", "soccer_finland_veikkausliiga"),
    "IRL": ("Ireland Premier Division", "soccer_ireland_premier"),
    "JPN": ("Japan J-League", "soccer_japan_j_league"),
    "MEX": ("Mexico Liga MX", "soccer_mexico_ligamx"),
    "NOR": ("Norway Eliteserien", "soccer_norway_eliteserien"),
    "POL": ("Poland Ekstraklasa", "soccer_poland_ekstraklasa"),
    "ROU": ("Romania Liga I", "soccer_romania_liga1"),
    "ROM": ("Romania Liga I", "soccer_romania_liga1"),
    "RUS": ("Russia Premier League", "soccer_russia_premier_league"),
    "SWE": ("Sweden Allsvenskan", "soccer_sweden_allsvenskan"),
    "SWZ": ("Switzerland Super League", "soccer_switzerland_superleague"),
    "CHE": ("Switzerland Super League", "soccer_switzerland_superleague"),
    "USA": ("USA MLS", "soccer_usa_mls"),
}


def file_md5(filepath: str) -> str:
    """Compute MD5 hash of a file."""
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def decimal_to_american(decimal_odds: float) -> int:
    """Convert decimal odds to American odds."""
    if decimal_odds is None or decimal_odds <= 1.0:
        return 0
    if decimal_odds >= 2.0:
        return int(round((decimal_odds - 1) * 100))
    else:
        return int(round(-100 / (decimal_odds - 1)))


def parse_csv_row(row: Dict, league_code: str) -> Optional[Dict]:
    """Parse a single CSV row into a normalized dict.

    Handles two formats:
      - Main leagues: HomeTeam/AwayTeam, FTHG/FTAG, PSH/PSD/PSA, etc.
      - Extra leagues: Home/Away, HG/AG, PSCH/PSCD/PSCA, etc.
    """
    try:
        # Handle both column naming conventions
        home = (row.get("HomeTeam") or row.get("Home") or "").strip()
        away = (row.get("AwayTeam") or row.get("Away") or "").strip()
        if not home or not away:
            return None

        # Parse date
        date_str = row.get("Date", "")
        time_str = row.get("Time", "12:00")
        if not date_str:
            return None

        # Handle different date formats
        for fmt in ["%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"]:
            try:
                dt = datetime.strptime(f"{date_str} {time_str}", f"{fmt} %H:%M")
                break
            except ValueError:
                continue
        else:
            return None

        commence_ts = int(dt.replace(tzinfo=timezone.utc).timestamp())

        # Parse scores (handle both column naming conventions)
        fthg = row.get("FTHG") or row.get("HG")
        ftag = row.get("FTAG") or row.get("AG")
        hthg = row.get("HTHG")
        htag = row.get("HTAG")

        result = {
            "home_team": home,
            "away_team": away,
            "commence_time": commence_ts,
            "date_str": date_str,
            "league_code": league_code,
            "home_score": int(fthg) if fthg and fthg.strip() else None,
            "away_score": int(ftag) if ftag and ftag.strip() else None,
            "ht_home_score": int(hthg) if hthg and hthg.strip() else None,
            "ht_away_score": int(htag) if htag and htag.strip() else None,
            "odds": {},
            "closing_odds": {},
        }

        # Parse bookmaker odds (main league format)
        for prefix, (name, key) in BOOKMAKER_MAP.items():
            h = row.get(f"{prefix}H")
            d = row.get(f"{prefix}D")
            a = row.get(f"{prefix}A")
            if h and d and a:
                try:
                    result["odds"][key] = {
                        "home": float(h),
                        "draw": float(d),
                        "away": float(a),
                    }
                except (ValueError, TypeError):
                    pass

        # Extra league format: Pinnacle closing odds as PSCH/PSCD/PSCA
        if not result["odds"].get("pinnacle"):
            psch = row.get("PSCH")
            pscd = row.get("PSCD")
            psca = row.get("PSCA")
            if psch and pscd and psca:
                try:
                    result["odds"]["pinnacle"] = {
                        "home": float(psch),
                        "draw": float(pscd),
                        "away": float(psca),
                    }
                except (ValueError, TypeError):
                    pass

        # Extra league format: Bet365 closing odds as B365CH/B365CD/B365CA
        if not result["odds"].get("bet365"):
            b365ch = row.get("B365CH")
            b365cd = row.get("B365CD")
            b365ca = row.get("B365CA")
            if b365ch and b365cd and b365ca:
                try:
                    result["odds"]["bet365"] = {
                        "home": float(b365ch),
                        "draw": float(b365cd),
                        "away": float(b365ca),
                    }
                except (ValueError, TypeError):
                    pass

        # Extra league format: Max odds as MaxCH/MaxCD/MaxCA
        if not result["odds"]:
            maxch = row.get("MaxCH")
            maxcd = row.get("MaxCD")
            maxca = row.get("MaxCA")
            if maxch and maxcd and maxca:
                try:
                    result["odds"]["max_market"] = {
                        "home": float(maxch),
                        "draw": float(maxcd),
                        "away": float(maxca),
                    }
                except (ValueError, TypeError):
                    pass

        # Parse closing odds (main league format)
        for prefix, (name, key) in CLOSING_BOOKMAKER_MAP.items():
            h = row.get(f"{prefix}H")
            d = row.get(f"{prefix}D")
            a = row.get(f"{prefix}A")
            if h and d and a:
                try:
                    result["closing_odds"][key] = {
                        "home": float(h),
                        "draw": float(d),
                        "away": float(a),
                    }
                except (ValueError, TypeError):
                    pass

        # Parse over/under 2.5 odds
        for prefix, key in [("P", "pinnacle"), ("B365", "bet365")]:
            over = row.get(f"{prefix}>2.5")
            under = row.get(f"{prefix}<2.5")
            if over and under:
                try:
                    result["odds"][f"{key}_ou25"] = {
                        "over": float(over),
                        "under": float(under),
                        "line": 2.5,
                    }
                except (ValueError, TypeError):
                    pass

        # Parse Asian handicap
        ahh = row.get("AHh")
        for prefix, key in [("PA", "pinnacle"), ("B365A", "bet365")]:
            ah_home = row.get(f"{prefix}HH")
            ah_away = row.get(f"{prefix}HA")
            if ahh and ah_home and ah_away:
                try:
                    result["odds"][f"{key}_ah"] = {
                        "handicap": float(ahh),
                        "home": float(ah_home),
                        "away": float(ah_away),
                    }
                except (ValueError, TypeError):
                    pass

        return result

    except Exception:
        return None


def ingest_file(conn: sqlite3.Connection, filepath: str, league_code: str,
                season: str, dry_run: bool = False) -> Dict:
    """Ingest a single CSV file into the database.

    Returns stats dict.
    """
    league_info = LEAGUE_MAP.get(league_code) or EXTRA_LEAGUE_MAP.get(league_code)
    if not league_info:
        return {"error": f"Unknown league code: {league_code}"}

    league_name, sport_key = league_info

    # Check if already ingested
    fhash = file_md5(filepath)
    existing = conn.execute(
        "SELECT id FROM ingestion_log WHERE file_hash = ? AND status = 'success'",
        (fhash,)
    ).fetchone()
    if existing:
        return {"skipped": True, "reason": "already_ingested"}

    stats = {"odds_rows": 0, "result_rows": 0, "errors": 0, "matches": 0}

    # Try multiple encodings; football-data.co.uk uses Latin-1 in older files
    rows = None
    for enc in ["utf-8-sig", "latin-1", "cp1252"]:
        try:
            with open(filepath, "r", encoding=enc) as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    if rows is None:
        return {"error": "Could not decode file"}

    stats["matches"] = len(rows)

    for row_data in rows:
        parsed = parse_csv_row(row_data, league_code)
        if not parsed:
            stats["errors"] += 1
            continue

        commence = parsed["commence_time"]
        # Use commence_time as snapshot (opening odds, approximate)
        snapshot_ts = commence - 86400  # Assume odds captured ~24h before

        # Insert game result
        if parsed["home_score"] is not None and parsed["away_score"] is not None:
            period_scores = None
            if parsed["ht_home_score"] is not None:
                period_scores = '{"1H": [%d, %d]}' % (
                    parsed["ht_home_score"], parsed["ht_away_score"]
                )

            if not dry_run:
                conn.execute("""
                    INSERT OR IGNORE INTO game_result (
                        source, source_event_id, sport_key, sport_id,
                        league, home_team, away_team, commence_time,
                        home_score, away_score,
                        ht_home_score, ht_away_score, period_scores,
                        status, completed
                    ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed', 1)
                """, (
                    "football_data_csv",
                    f"fd_{league_code}_{parsed['date_str']}_{parsed['home_team']}",
                    sport_key,
                    league_name,
                    parsed["home_team"],
                    parsed["away_team"],
                    commence,
                    parsed["home_score"],
                    parsed["away_score"],
                    parsed.get("ht_home_score"),
                    parsed.get("ht_away_score"),
                    period_scores,
                ))
            stats["result_rows"] += 1

        # Insert odds (moneyline / h2h)
        for bookmaker, odds in parsed["odds"].items():
            if "_ou25" in bookmaker or "_ah" in bookmaker:
                continue  # Handle separately below

            is_pinnacle = 1 if bookmaker == "pinnacle" else 0

            for side, outcome in [("home", parsed["home_team"]),
                                  ("draw", "Draw"),
                                  ("away", parsed["away_team"])]:
                decimal_odds = odds.get(side)
                if not decimal_odds or decimal_odds <= 1.0:
                    continue

                american = decimal_to_american(decimal_odds)
                source_id = f"fd_{league_code}_{parsed['date_str']}_{parsed['home_team']}"

                if not dry_run:
                    conn.execute("""
                        INSERT INTO historical_odds (
                            source, source_id, snapshot_timestamp,
                            sport_key, sport_id, league,
                            home_team, away_team, commence_time,
                            market, outcome, point, period,
                            bookmaker, price_american, price_decimal,
                            is_pinnacle
                        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, 'h2h', ?, NULL, 'full_game',
                                  ?, ?, ?, ?)
                    """, (
                        "football_data_csv", source_id, snapshot_ts,
                        sport_key, league_name,
                        parsed["home_team"], parsed["away_team"], commence,
                        outcome, bookmaker, american, decimal_odds, is_pinnacle,
                    ))
                stats["odds_rows"] += 1

        # Insert over/under 2.5 odds
        for bookmaker_key, ou_odds in parsed["odds"].items():
            if "_ou25" not in bookmaker_key:
                continue
            book = bookmaker_key.replace("_ou25", "")
            is_pinnacle = 1 if book == "pinnacle" else 0
            line = ou_odds.get("line", 2.5)

            for side in ["over", "under"]:
                decimal_odds = ou_odds.get(side)
                if not decimal_odds or decimal_odds <= 1.0:
                    continue
                american = decimal_to_american(decimal_odds)
                source_id = f"fd_{league_code}_{parsed['date_str']}_{parsed['home_team']}"

                if not dry_run:
                    conn.execute("""
                        INSERT INTO historical_odds (
                            source, source_id, snapshot_timestamp,
                            sport_key, sport_id, league,
                            home_team, away_team, commence_time,
                            market, outcome, point, period,
                            bookmaker, price_american, price_decimal,
                            is_pinnacle
                        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, 'totals', ?, ?, 'full_game',
                                  ?, ?, ?, ?)
                    """, (
                        "football_data_csv", source_id, snapshot_ts,
                        sport_key, league_name,
                        parsed["home_team"], parsed["away_team"], commence,
                        side.capitalize(), line, book, american, decimal_odds,
                        is_pinnacle,
                    ))
                stats["odds_rows"] += 1

        # Insert Asian handicap odds
        for bookmaker_key, ah_odds in parsed["odds"].items():
            if "_ah" not in bookmaker_key:
                continue
            book = bookmaker_key.replace("_ah", "")
            is_pinnacle = 1 if book == "pinnacle" else 0
            handicap = ah_odds.get("handicap", 0)

            for side, team in [("home", parsed["home_team"]),
                               ("away", parsed["away_team"])]:
                decimal_odds = ah_odds.get(side)
                if not decimal_odds or decimal_odds <= 1.0:
                    continue
                point = handicap if side == "home" else -handicap
                american = decimal_to_american(decimal_odds)
                source_id = f"fd_{league_code}_{parsed['date_str']}_{parsed['home_team']}"

                if not dry_run:
                    conn.execute("""
                        INSERT INTO historical_odds (
                            source, source_id, snapshot_timestamp,
                            sport_key, sport_id, league,
                            home_team, away_team, commence_time,
                            market, outcome, point, period,
                            bookmaker, price_american, price_decimal,
                            is_pinnacle
                        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, 'spreads', ?, ?, 'full_game',
                                  ?, ?, ?, ?)
                    """, (
                        "football_data_csv", source_id, snapshot_ts,
                        sport_key, league_name,
                        parsed["home_team"], parsed["away_team"], commence,
                        team, point, book, american, decimal_odds, is_pinnacle,
                    ))
                stats["odds_rows"] += 1

    # Log ingestion
    if not dry_run:
        conn.execute("""
            INSERT OR REPLACE INTO ingestion_log (
                source, sport_key, query_date, markets,
                status, records_ingested, events_found,
                file_path, file_hash
            ) VALUES (?, ?, ?, 'h2h,totals,spreads', 'success', ?, ?, ?, ?)
        """, (
            "football_data_csv", sport_key, season,
            stats["odds_rows"], stats["matches"],
            filepath, fhash,
        ))
        conn.commit()

    return stats


def detect_league_code(filepath: str) -> Optional[str]:
    """Detect the league code from the file path.

    Checks both the filename and the parent directory name.
    Directory structure: historical_data/{LEAGUE_CODE}/{SEASON}.csv
    """
    basename = os.path.splitext(os.path.basename(filepath))[0]
    # Check filename first
    if basename in LEAGUE_MAP or basename in EXTRA_LEAGUE_MAP:
        return basename
    # Check parent directory name
    parent = os.path.basename(os.path.dirname(filepath))
    if parent in LEAGUE_MAP or parent in EXTRA_LEAGUE_MAP:
        return parent
    return None


def detect_season(filepath: str, rows: List[Dict] = None) -> str:
    """Detect the season from the file content."""
    if rows:
        # Try to read the first row's date
        date_str = rows[0].get("Date", "")
        for fmt in ["%d/%m/%Y", "%d/%m/%y"]:
            try:
                dt = datetime.strptime(date_str, fmt)
                # Season is determined by year. Aug-Dec = that year, Jan-Jul = prior year
                if dt.month >= 8:
                    return f"{dt.year}-{dt.year+1}"
                else:
                    return f"{dt.year-1}-{dt.year}"
            except ValueError:
                continue
    return "unknown"


def main():
    parser = argparse.ArgumentParser(
        description="Ingest football-data.co.uk CSVs into historical schema")
    parser.add_argument("--dir", default="historical_data/",
                        help="Directory containing CSV files")
    parser.add_argument("--file", help="Specific file to ingest")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    # Initialize schema if needed
    conn = sqlite3.connect(os.path.normpath(DB_PATH))
    schema_path = os.path.join(os.path.dirname(__file__), "..", "db", "historical_schema.sql")
    if os.path.exists(schema_path):
        with open(schema_path) as f:
            conn.executescript(f.read())
        print("Schema initialized")

    if args.file:
        files = [args.file]
    else:
        csv_dir = os.path.normpath(
            os.path.join(os.path.dirname(__file__), "..", "..", args.dir)
        )
        if not os.path.isdir(csv_dir):
            print(f"Directory not found: {csv_dir}")
            return
        # Walk subdirectories: historical_data/{LEAGUE_CODE}/{SEASON}.csv
        files = []
        for root, dirs, filenames in os.walk(csv_dir):
            for fn in sorted(filenames):
                if fn.endswith(".csv"):
                    files.append(os.path.join(root, fn))
        files.sort()

    if not files:
        print("No CSV files found")
        return

    print(f"Found {len(files)} CSV files")
    if args.dry_run:
        print("DRY RUN -- no changes\n")

    total_stats = {"files": 0, "matches": 0, "odds_rows": 0, "result_rows": 0}

    for filepath in files:
        league_code = detect_league_code(filepath)
        if not league_code:
            print(f"  SKIP {os.path.basename(filepath)} -- unknown league code")
            continue

        # Detect season from file content
        first_rows = []
        for enc in ["utf-8-sig", "latin-1", "cp1252"]:
            try:
                with open(filepath, "r", encoding=enc) as f:
                    reader = csv.DictReader(f)
                    for i, row in enumerate(reader):
                        first_rows.append(row)
                        if i >= 2:
                            break
                break
            except (UnicodeDecodeError, UnicodeError):
                continue
        season = detect_season(filepath, first_rows)

        league_info = LEAGUE_MAP.get(league_code) or EXTRA_LEAGUE_MAP.get(league_code)
        league_name = league_info[0] if league_info else league_code

        print(f"\n  {os.path.basename(filepath)}: {league_name} ({season})")

        stats = ingest_file(conn, filepath, league_code, season, args.dry_run)

        if stats.get("skipped"):
            print(f"    Already ingested, skipping")
            continue
        if stats.get("error"):
            print(f"    Error: {stats['error']}")
            continue

        print(f"    Matches: {stats['matches']}, Odds rows: {stats['odds_rows']}, "
              f"Results: {stats['result_rows']}, Errors: {stats['errors']}")

        total_stats["files"] += 1
        total_stats["matches"] += stats["matches"]
        total_stats["odds_rows"] += stats["odds_rows"]
        total_stats["result_rows"] += stats["result_rows"]

    conn.close()

    print(f"\n{'='*50}")
    print(f"Total: {total_stats['files']} files, {total_stats['matches']} matches, "
          f"{total_stats['odds_rows']} odds rows, {total_stats['result_rows']} results")


if __name__ == "__main__":
    main()
