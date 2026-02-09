"""Cli entry point for everything."""
import datetime as dt

import caffeine
import typer

from rich import print

from src.utils.gm_logging import setup_logging
from src.utils.config import Config
from src.bet import browsers

from src import db, global_config as conf
from src.utils import async_pool
from src.bet import amount as bet_amount
from src.book.bovada import txn_history
from src.book.bovada import core as bv
from src.book.betwhale import core as bw
from src.book.betonline import core as bo
from src.book.everygame import core as eg
from src.book.sbetting import core as sb
from src.db.cleanup import find_similar_teams
from src.match_bet import arb
from src.report import stats
from src.pod import fetch as pod
from src.pod import logger as pod_logger
from src.pod import maps



config = Config("../config.toml").get_config()
logger = setup_logging()

app = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
config_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
db_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
monitor_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
shop_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
auth_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)

app.add_typer(config_cmd, name="config", help="Configure settings in the config file.", rich_help_panel="Utils and Configs")
app.add_typer(db_cmd, name="db", help="Database commands.", rich_help_panel="Utils and Configs")
app.add_typer(monitor_cmd, name="monitor", help="Health monitoring commands.", rich_help_panel="Monitoring")
app.add_typer(shop_cmd, name="shop", help="Line shopping commands.", rich_help_panel="Line Shopping")
app.add_typer(auth_cmd, name="auth-manage", help="Manage authentication tokens.", rich_help_panel="Authentication")


@app.command("auth", rich_help_panel="Utils and Configs")
def auth(site: str = typer.Option(None, "--site", "-s", help="The site to sync.")):
    """Authenticate to various sites."""
    if site:
        auth_fcn = maps.SITE_AUTH_FCN[site.strip().lower()]
        auth_fcn(force=True)
    else:
        for site, auth_fcn in maps.SITE_AUTH_FCN.items():
            auth_fcn()


@app.command("run", rich_help_panel="Main Commands")
def run(no_bet: bool = typer.Option(False, "--no-bet", "-b", help="Whether to place bets.")):
    """Run the main loop."""
    import os
    try:
        os.nice(10)  # Lower CPU priority - yield to other processes
    except OSError:
        pass  # May fail if already niced or insufficient perms
    try:
        caffeine.on(display=False)
        pod.run(place_bets=not no_bet)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            async_pool.cleanup_all()
        except Exception:
            pass
        try:
            browsers.shutdown()
        except Exception:
            pass
        try:
            caffeine.off()
        except Exception:
            pass


@app.command("sync", rich_help_panel="Main Commands")
def sync(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    number: int = typer.Option(3, "--number", "-n", help="Number of pages to search through.")
):
    """Sync txns."""
    if site:
        sync_fcn = maps.SITE_SYNC_FCN[site.strip().lower()]
        sync_fcn(n_pages=number)
    else:
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            sync_fcn(n_pages=number)


@app.command("bal", rich_help_panel="Metrics and Stats")
def balance():
    """Get the balance across all active books."""
    print("[bold]Current Book Balances[/bold]")
    print("=" * 50)
    
    total_balance = 0.0
    active_books = []
    
    for book_name, balance_fcn in maps.BALANCE_FCN_BY_BOOK.items():
        book_config = config.get(f"books.{book_name}")
        if not book_config or not book_config.get("is_active"):
            continue
            
        try:
            bal = balance_fcn()
            if bal > 0:
                total_balance += bal
                active_books.append((book_name, bal))
                print(f"{book_name.title():15} ${bal:>10,.2f}")
        except Exception as e:
            print(f"{book_name.title():15} [red]Error: {str(e)[:40]}[/red]")
    
    print("=" * 50)
    print(f"[bold]Total Bankroll: ${total_balance:,.2f}[/bold]")
    
    # Update config suggestion
    if total_balance > 0 and abs(total_balance - config.get("bet_config.bankroll", 0)) > 50:
        print(f"\n[yellow]Update config.toml with:[/yellow]")
        print(f"bankroll = {int(total_balance)}")


@app.command("scrape", rich_help_panel="Main Commands")
def scrape(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    all_sports: bool = typer.Option(False, "--all-sports", "-a", help="Scrape all sports?."),
    async_: bool = typer.Option(False, "--async", help="Run async.")
):
    """Scrape the site."""
    if site:
        if async_:
            async_pool.scrape(site, all_sports)
            return
        scrape_fcn = maps.SITE_SCRAPE_FCN[site.strip().lower()]
        scrape_fcn(all_sports=all_sports)
    else:
        for site, fcn in maps.SITE_SCRAPE_FCN.items():
            if async_:
                async_pool.scrape(site, all_sports)
            else:
                fcn(all_sports=all_sports)


@app.command("arb", rich_help_panel="Main Commands")
def run_arb(
    all_events: bool = typer.Option(True, "--all-events", "-a", help="Run on all events."),
    forever: bool = typer.Option(False, "--forever", "-f", help="Run forever."),
    limit_alerts: int = typer.Option(1000, "--limit-alerts", "-l", help="# of previous alerts to search events for."),
    match_string: str = typer.Option(None, "--match-string", "-m", help="Run forever."),
    max_bet: bool = typer.Option(False, "--max-bet", "-b", help="Bet the max amount possible."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print everything.")
):
    """Search events for arb opportunities."""
    while True:
        if all_events:
            arb.run_once(match_string=match_string, max_bet=max_bet, verbose=verbose)
        else:
            arb.monitor_alerts(limit_alerts=limit_alerts)
        if not forever:
            break


@app.command("stats", rich_help_panel="Metrics and Stats")
def bet_stats(
    daily: bool = typer.Option(False, "--daily", "-d", help="Whether to run daily stats."),
    n_pages: int = typer.Option(1, "--n-pages", "-n", help="The number of pages to scrape."),
    no_sync: bool = typer.Option(False, "--no-sync", help="Whether to run the sync.")
):
    """Get stats on bets."""
    if not no_sync and not daily:
        if conf.BetOnline.IS_ACTIVE:
            bo.refresh_auth_token()
        if conf.SBetting.IS_ACTIVE:
            sb.refresh_auth_token()
        if conf.Bovada.IS_ACTIVE:
            txn_history.validate(n_pages=1, verbose=False)
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            try:
                sync_fcn(n_pages=n_pages)
            except Exception as e:
                print(f"Failed to sync {site}: {e}")

    if daily:
        if n_pages == 1:
            n_pages = 10
        return stats.print_daily_bet_stats_by_book(n_pages)
    return stats.print_bet_stats()


@app.command("clean", rich_help_panel="Utils and Configs")
def clean(sport_id: int = typer.Option(1, "--sport-id", "-s", help="Sport ID to look for similar names.")):
    find_similar_teams(sport_id=sport_id)


@app.command("bet", rich_help_panel="Main Commands")
def bet_fcn(
    line_ids: str = typer.Option(..., "--line-ids", "-l", help="Comma separated line ids."),
    alert_ids: str = typer.Option(..., "--alert-ids", "-a", help="Comma separated alert ids.")
):
    """Place bet on existing line."""
    lineids = [int(x) for x in line_ids.split(",")]
    alertids = [int(x) for x in alert_ids.split(",")]
    assert len(lineids) == len(alertids), f"Lengths must be the same... Got {line_ids}, {alert_ids}"
    with db.get_session() as session:
        for line_id, alert_id in zip(lineids, alertids):
            line = session.query(db.Line).filter(db.Line.id == line_id).first()
            alert = session.query(db.PodAlert).filter(db.PodAlert.id == alert_id).first()
            if not line or not alert:
                print(f"Line or alert not found: {line_id}={line}, {alert_id}={alert}")
                continue
            amount = bet_amount.get_bet_amount(line, alert)
            if amount <= 0:
                pod_logger.info(f"      $0 bet amount for {line.book.name}. Skipping.")
                continue
            if len(lineids) > 3:
                if alert.bet_limit <= 10000:
                    new_amount = round(amount / (len(lineids) - 2) * 1.5, 2)
                    pod_logger.info(
                        f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                    )
                    amount = new_amount

            bet_fcn = maps.BET_FCN_BY_BOOK_ID[line.book_id]
            bet_fcn(session, line, alert, amount=amount)


@app.command("inspect", rich_help_panel="Metrics and Stats")
def inspect_bets():
    """Inspect recent bets."""
    with db.get_session() as session:
        bets = session.query(
            db.Bet
        ).filter(
            db.Bet.alert_id > 0
        ).order_by(
            db.Bet.created_at.desc()
        ).limit(10).all()
        for bet in bets[::-1]:
            color = "green" if bet.status == "SUCCESS" else "red"
            print(
                f"[{color}][{bet.created_at}] {bet.__repr__()} - {bet.fail_reason[:50] if bet.fail_reason else ''}[/{color}]"
            )
        print(f"[{dt.datetime.utcnow()}] <-- Current Time")


@db_cmd.command("init")
def db_init():
    """Initialize the database."""
    db.init_db()


@db_cmd.command("update")
def db_update():
    """Initialize the database."""
    db.update_db()


@config_cmd.command("show")
def show_config(prefix: str = typer.Option(..., "--prefix", "-p", help="Config key prefix to display")):
    """Show the current configuration."""
    config = Config("config.toml").get_config()
    def display_config(config, prefix=""):
        for key, value in config.items():
            if isinstance(value, dict):
                display_config(value, f"{prefix}{key}.")
            else:
                print(f"[green bold]{prefix}{key}[/green bold]: {value}")
                
    display_config(config)


@app.command("bw", rich_help_panel="Utils and Configs")
def bw_auth(auth_token: str):
    """Update BetWhale auth token easily"""
    bw.update_auth_token(auth_token)


@app.command("eg", rich_help_panel="Utils and Configs")
def eg_auth(auth_token: str):
    """Update EveryGame auth token easily"""
    eg.update_auth_token(auth_token)


@app.command("bv", rich_help_panel="Utils and Configs")
def bv_auth(auth_token: str):
    """Update Bovada auth token easily"""
    bv.update_auth(auth_token)


@app.command("eval", rich_help_panel="ML")
def ml_eval(n_days: int = typer.Option(7, "--n-days", "-n", help="Days to eval model.")):
    """Run ML eval on last n days."""
    from src.ml.eval import evaluate_model
    evaluate_model(n_days)


@app.command("browse", rich_help_panel="Utils and Configs")
def browse():
    """Open the browser with the proxy."""
    browsers.get_browser(headless=False, proxy=True)


@monitor_cmd.command("run")
def monitor_run(
    services: str = typer.Option("odds,executor", "--services", "-s", help="Comma-separated services to monitor")
):
    """Run health monitoring for specified services."""
    import asyncio
    from src.monitor.heartbeat import heartbeat
    
    service_list = [s.strip() for s in services.split(",")]
    
    async def odds_check() -> bool:
        """Check if odds service is alive."""
        # TODO: Implement actual OddsService.is_alive check
        return True
    
    async def executor_check() -> bool:
        """Check if bet executor service is alive."""
        # TODO: Implement actual BetService.is_alive check
        return True
    
    async def run_monitors():
        tasks = []
        
        if "odds" in service_list:
            tasks.append(asyncio.create_task(heartbeat("odds", odds_check)))
            logger.info("Started odds service monitor")
            
        if "executor" in service_list:
            tasks.append(asyncio.create_task(heartbeat("executor", executor_check)))
            logger.info("Started executor service monitor")
            
        await asyncio.gather(*tasks)
    
    try:
        asyncio.run(run_monitors())
    except KeyboardInterrupt:
        logger.info("Monitoring stopped")


@shop_cmd.command("aggregate")
def shop_aggregate(
    sport_id: int = typer.Option(None, "--sport", "-s", help="Sport ID to aggregate"),
    min_edge: int = typer.Option(50, "--min-edge", "-e", help="Minimum edge in basis points")
):
    """Aggregate best lines across all books."""
    from src.line_shopping.aggregator import LineAggregator
    
    aggregator = LineAggregator()
    
    # Run aggregation
    import asyncio
    all_best_lines = asyncio.run(aggregator.aggregate_all_events_async(sport_id))
    
    logger.info(f"Aggregated {len(all_best_lines)} events")
    
    # Find opportunities
    opportunities = aggregator.find_line_shopping_opportunities(min_edge_bps=min_edge)
    
    if opportunities:
        print(f"\n[green]Found {len(opportunities)} line shopping opportunities:[/green]")
        for opp in opportunities[:20]:  # Show top 20
            event = opp.event
            print(
                f"\n{event.away_team.name} @ {event.home_team.name} - "
                f"{opp.market} {opp.side} {opp.value or ''}"
            )
            print(
                f"  Best: {opp.best_odds:+d} @ {opp.best_book.name} "
                f"(+{opp.edge_bps}bps vs next best)"
            )
    else:
        print("[yellow]No line shopping opportunities found[/yellow]")


@shop_cmd.command("route")
def shop_route(
    event_id: int = typer.Argument(..., help="Event ID to route bet for"),
    market: str = typer.Argument(..., help="Market type (Spread/Total/MoneyLine)"),
    side: str = typer.Argument(..., help="Side (home/away/over/under)"),
    amount: float = typer.Option(None, "--amount", "-a", help="Bet amount"),
    period: str = typer.Option("game", "--period", "-p", help="Game period")
):
    """Find optimal routing for a bet."""
    from src.line_shopping.router import BetRouter
    
    router = BetRouter()
    
    decision = router.find_best_route(
        event_id=event_id,
        market=market,
        side=side,
        period=period,
        target_amount=amount
    )
    
    if not decision.primary_route:
        print("[red]No valid routes found[/red]")
        return
        
    print(f"\n[green]Routing plan for ${decision.total_amount:.2f}:[/green]")
    
    # Primary route
    primary = decision.primary_route
    print(
        f"\nPrimary: ${decision.total_amount - sum(a for _, a in decision.overflow_routes):.2f} "
        f"@ {primary.book_name} ({primary.odds:+d})"
    )
    print(f"  Heat level: {primary.heat_level:.0%}")
    print(f"  Max bet: ${primary.max_bet:.2f}")
    
    # Overflow routes
    if decision.overflow_routes:
        print("\nOverflow routes:")
        for route, amount in decision.overflow_routes:
            print(f"  ${amount:.2f} @ {route.book_name} ({route.odds:+d})")
            
    print(f"\n[cyan]Expected value: ${decision.expected_value:.2f}[/cyan]")


@shop_cmd.command("steam")
def shop_steam(
    minutes: int = typer.Option(30, "--minutes", "-m", help="Minutes to look back"),
    follow: bool = typer.Option(False, "--follow", "-f", help="Continuously monitor")
):
    """Monitor for steam moves."""
    from src.line_shopping.monitor import LineMonitor
    import asyncio
    
    monitor = LineMonitor()
    
    if follow:
        print("[green]Starting continuous steam monitoring...[/green]")
        try:
            asyncio.run(monitor.monitor_lines())
        except KeyboardInterrupt:
            print("\n[yellow]Monitoring stopped[/yellow]")
    else:
        # Check recent steam
        steam_moves = monitor.get_recent_steam(minutes)
        
        if steam_moves:
            print(f"\n[green]Found {len(steam_moves)} steam moves:[/green]")
            for steam in steam_moves:
                print(f"\n{steam.event_id} - {steam.market} {steam.side}")
                print(f"  Confidence: {steam.steam_confidence:.0%}")
                print(f"  Books moved: {steam.books_moved}")
                print(f"  Max movement: {steam.max_movement}")
                
                if monitor.should_follow_steam(steam):
                    print("  [cyan]RECOMMENDED TO FOLLOW[/cyan]")
        else:
            print(f"[yellow]No steam moves in last {minutes} minutes[/yellow]")


@shop_cmd.command("heat")
def shop_heat():
    """Check account heat levels."""
    from src.db import get_session, Book, AccountStatus
    
    with get_session() as session:
        books = session.query(Book).all()
        
        print("\n[bold]Account Heat Levels:[/bold]")
        print("-" * 40)
        
        for book in books:
            heat = AccountStatus.update_heat_level(session, book.id)
            status = AccountStatus.get_or_create(session, book_id=book.id)
            
            # Color code heat level
            if heat < 0.3:
                color = "green"
            elif heat < 0.7:
                color = "yellow"
            else:
                color = "red"
                
            print(f"{book.name:15} [{color}]{heat:.0%}[/{color}]", end="")
            
            if status.is_limited:
                print(" [red](LIMITED)[/red]", end="")
                
            print(f"  Max: ${status.max_bet_default:.0f}")
            
        # Show safe books
        safe_books = AccountStatus.get_safe_books(session)
        print(f"\n[green]Safe books ({len(safe_books)}):[/green]")
        for book_name, heat in safe_books.items():
            print(f"  {book_name}: {heat:.0%}")


# Auth management commands
# Line shopping commands
@shop_cmd.command("update")
def shop_update(sport_id: int = typer.Option(None, help="Sport ID to update")):
    """Update best lines for all active events."""
    from src.line_shopping.aggregator import LineAggregator
    import asyncio
    
    session = db.get_session()
    aggregator = LineAggregator(session)
    
    print("Updating best lines for active events...")
    
    # Run async aggregation
    results = asyncio.run(aggregator.aggregate_all_events_async(sport_id))
    
    print(f"[green]✓ Updated best lines for {len(results)} events[/green]")
    
    # Show summary
    opportunities = aggregator.find_line_shopping_opportunities()
    if opportunities:
        print(f"\n[bold]Found {len(opportunities)} line shopping opportunities:[/bold]")
        for opp in opportunities[:10]:  # Show top 10
            print(f"  {opp.event.home_team.name} vs {opp.event.away_team.name}")
            print(f"    {opp.market} {opp.side}: {opp.best_odds:+d} @ {opp.best_book.name}")
            print(f"    Edge: +{opp.edge_bps}bps over {opp.books_available} books")


@shop_cmd.command("stats")
def shop_stats():
    """Show line shopping statistics."""
    from src.line_shopping.router import BetRouter
    
    session = db.get_session()
    router = BetRouter(session)
    
    stats = router.get_line_shopping_stats()
    
    print("[bold]Line Shopping Statistics (Last 7 Days)[/bold]")
    print("=" * 50)
    print(f"Average Edge: {stats['avg_edge_bps']} basis points")
    print(f"Total Opportunities: {stats['total_opportunities']}")
    print(f"Potential Savings: ${stats['potential_savings']:.2f}")
    print(f"Books Used: {stats['books_used']}")
    
    
@shop_cmd.command("arbs")
def shop_arbs(min_profit: float = typer.Option(0.5, help="Minimum profit %")):
    """Find arbitrage opportunities."""
    from src.line_shopping.router import BetRouter
    
    session = db.get_session()
    router = BetRouter(session)
    
    # First update lines
    print("Updating lines...")
    from src.line_shopping.aggregator import LineAggregator
    import asyncio
    aggregator = LineAggregator(session)
    asyncio.run(aggregator.aggregate_all_events_async())
    
    # Find arbs
    arbs = router.aggregator.find_arbitrage_opportunities(min_profit)
    
    if not arbs:
        print(f"[yellow]No arbitrage opportunities found above {min_profit}% profit[/yellow]")
        return
        
    print(f"[bold green]Found {len(arbs)} arbitrage opportunities:[/bold green]")
    print("=" * 80)
    
    for arb in arbs:
        event = session.query(db.Event).get(arb['event_id'])
        print(f"\n{event.home_team.name} vs {event.away_team.name}")
        print(f"Market: {arb['market']} ({arb['period']})")
        print(f"  {arb['side1']}: {arb['odds1']:+d} @ {arb['book1']}")
        print(f"  {arb['side2']}: {arb['odds2']:+d} @ {arb['book2']}")
        print(f"  [green]Profit: {arb['profit_pct']}%[/green]")


@auth_cmd.command("fetch")
def auth_fetch(book: str = typer.Argument(..., help="Book name to fetch token for")):
    """Interactively fetch auth token for a specific book."""
    from src.bet.auth_manager import AuthManager
    
    manager = AuthManager()
    print(f"Starting interactive login for {book.title()}...")
    print("A browser window will open. Please login and the token will be captured automatically.")
    
    token = manager.fetch_token_interactive(book)
    
    if token:
        manager.save_token(book, token)
        print(f"[green]✓ Successfully fetched and saved token for {book.title()}[/green]")
    else:
        print(f"[red]✗ Failed to fetch token for {book.title()}[/red]")


@auth_cmd.command("validate")
def auth_validate(book: str = typer.Option(None, help="Specific book to validate")):
    """Validate existing auth tokens."""
    from src.bet.auth_manager import AuthManager
    
    manager = AuthManager()
    
    if book:
        valid = manager.validate_token(book)
        if valid:
            print(f"[green]✓ {book.title()}: valid[/green]")
        else:
            print(f"[red]✗ {book.title()}: invalid or missing[/red]")
    else:
        # Validate all
        books = ['bovada', 'betonline', 'betwhale', 'everygame', 'sbetting', 'betus', 'betnow', 'nitro']
        
        print("Validating auth tokens for all books:")
        print("-" * 40)
        
        for book_name in books:
            valid = manager.validate_token(book_name)
            if valid:
                print(f"[green]✓ {book_name.title():12} valid[/green]")
            else:
                print(f"[red]✗ {book_name.title():12} invalid or missing[/red]")


@auth_cmd.command("refresh-all")
def auth_refresh_all():
    """Interactively refresh tokens for all active books."""
    from src.bet.auth_manager import AuthManager
    
    manager = AuthManager()
    
    print("Checking auth tokens for all active books...")
    print("You will be prompted to login for any missing or expired tokens.")
    print("-" * 60)
    
    manager.refresh_all_tokens()
    
    print("-" * 60)
    print("Token refresh complete!")


@auth_cmd.command("status")
def auth_status():
    """Show current auth token status."""
    from src.bet.auth_manager import AuthManager
    
    manager = AuthManager()
    
    print("[bold]Authentication Token Status[/bold]")
    print("=" * 60)
    
    books = ['bovada', 'betonline', 'betwhale', 'everygame', 'sbetting', 'betus', 'betnow', 'nitro']
    
    for book_name in books:
        book_config = config.get(f"books.{book_name}")
        if not book_config:
            continue
            
        is_active = book_config.get("is_active", False)
        is_betting = book_config.get("is_betting_active", False)
        has_token = manager.validate_token(book_name)
        
        status_parts = []
        
        # Active status
        if is_active:
            status_parts.append("[green]ACTIVE[/green]")
        else:
            status_parts.append("[yellow]INACTIVE[/yellow]")
            
        # Betting status
        if is_betting:
            status_parts.append("[green]BETTING[/green]")
        else:
            status_parts.append("[yellow]NO-BET[/yellow]")
            
        # Token status
        if has_token:
            status_parts.append("[green]TOKEN✓[/green]")
        else:
            status_parts.append("[red]TOKEN✗[/red]")
            
        status_str = " | ".join(status_parts)
        print(f"{book_name.title():12} {status_str}")
    
    print("=" * 60)
    print("\nUse 'gm auth-manage fetch <book>' to update tokens")
    print("Use 'gm auth-manage refresh-all' to update all active books")
