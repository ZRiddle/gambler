"""Handle BetWhale WebSocket.

Possible keys in payload/data:
- restrictions = max_bet
- gambler = player id
- sportEventListByFilters = scrape games
- onUpdateBet = bet status update
- bets = place bet response with bet id

"""
import asyncio
import functools
import io
import time
from typing import Optional, Callable, Dict, List
import signal
import sys

import websocket
import json
import ssl

from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import yellow, red, cyan
from src.book.betwhale import logger
from src.book.betwhale import core as bw
from src.book.betwhale.ws import place_bet, restrictions, scrape_games, scrape_lines, txn_history, update_bet
from src.book.betwhale.ws.resp_register import Register
from src.db import get_session, Bet, Event, Line, PodAlert, Book, get_matching_lines
from src.pod import pod_scraper
from src.utils import odds
from src.utils.amounts import round_amount

WS_URL = "wss://betwhale-gql.databet.cloud/graphql"
WS_HEADERS = {
    "Host": "betwhale-gql.databet.cloud",
    "Origin": "https://betwhale.ag",
    "Pragma": "no-cache",
    "Sec-Websocket-Protocol": "graphql-ws",
    "Sec-Websocket-Version": "13",
    "Upgrade": "websocket",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
}


_ALWAYS_MAX_BET = False
_LAST_BET_TIME: Dict[int, float] = {}


_PLAYER_ID = None


class TimeoutException(Exception):   # Custom exception class
    pass


# Redefine sys.excepthook to suppress tracebacks for TimeoutException
def custom_excepthook(exctype, value, tb):
    if exctype == TimeoutException:
        print("Timeout suppressed.")
    else:
        sys.__excepthook__(exctype, value, tb)


sys.excepthook = custom_excepthook


def timeout_handler(signum, frame):  # Custom signal handler
    raise TimeoutException()


def break_after(seconds=2):
    def function(function):
        def wrapper(*args, **kwargs):
            original_stderr = sys.stderr
            sys.stderr = io.StringIO()  # Redirect to a StringIO to suppress output

            try:
                signal.signal(signal.SIGALRM, timeout_handler)
                signal.alarm(seconds)
                try:
                    # print(f"Running function w/ timeout = {seconds} sec.")
                    res = function(*args, **kwargs)
                    signal.alarm(0)      # Clear alarm
                    return res
                except TimeoutException:
                    signal.alarm(0)  # Clear alarm
                    # sys.exc_info()
                    # print(u'Oops, timeout: %s sec reached.' % seconds, function.__name__, args, kwargs)
                return
            finally:
                signal.alarm(0)  # Clear alarm
                sys.stderr = original_stderr  # Restore the original sys.stderr
        return wrapper
    return function


def get_init_payload(account_id):
    auth_data = bw.get_auth_data(account_id)
    return {
        "type": "connection_init",
        "payload": {
            "headers": {
                "X-Auth-Token": auth_data["X-Auth-Token"]
            }
        }
    }


def get_player_id_payload():
    return {
        "type": "start",
        "payload": {
            "variables": {},
            "extensions": {},
            "operationName": "GetGambler",
            "query": "query GetGambler {\n  gambler {\n    ...Gambler\n  }\n}\n\nfragment Gambler on Gambler {\n  id\n  settings {\n    name\n    value\n  }\n}",
        }
    }


async def parse_player_id(resp: dict) -> Optional[str]:
    """Parse player id

    {"payload":{"data":{"gambler":{"id":"PLAYER_ID","settings":[{"name":"betslipOddUpdateStrategy","value":"\"acceptHigher\""},{"name":"matchView","value":"\"column\""}]}}},"id":"1","type":"data"}
    """
    global _PLAYER_ID
    try:
        msg_num = int(resp.get("id", 0))
        _PLAYER_ID = resp["payload"]["data"]["gambler"]["id"]
        logger.info(f"[WS][{msg_num}] < Got player_id: {_PLAYER_ID}")
    except:
        logger.error(f"Failed to parse player id: {resp}")
        return None


class BetWhaleWebSocket:
    def __init__(self, account_id):
        self.account_id = account_id
        self.msg_num: int = -1
        self.register: Register = Register()
        self.msg_todo: Dict[int, dict] = {}
        self.conf = conf.BETWHALE_CONFIGS[account_id]

    async def __aenter__(self):
        ssl_context = ssl.SSLContext()
        ssl_context.verify_mode = ssl.CERT_NONE
        ssl_context.check_hostname = False

        # websocket.enableTrace(True)
        # start run_forever as thread. request keep alive pings every 10 seconds with 5 second timeouts
        extra_headers = {k: v for k, v in WS_HEADERS.items()}
        # extra_headers["Sec-Websocket-Key"] = "sHdQAxCYkGRaSnglEq8LbA=="
        # extra_headers["Sec-Websocket-Accept"] = "PNISJOlFEpiThaBmy87yNDUraVo="
        if self.conf.PROXY.is_active:
            self.websocket = websocket.create_connection(
                WS_URL,
                extra_headers=extra_headers,
                subprotocols=["graphql-ws"],
                ssl=ssl_context,
                proxy_type=self.conf.PROXY.proxy_type,
                http_proxy_host=self.conf.PROXY.url,
                http_proxy_port=self.conf.PROXY.port,
                http_proxy_auth=(self.conf.PROXY.username, self.conf.PROXY.password),
            )
        else:
            self.websocket = websocket.create_connection(
                WS_URL,
                extra_headers=extra_headers,
                subprotocols=["graphql-ws"],
                ssl=ssl_context,
            )

        await self.init_conn()
        await self.get_player_id()
        await self.subscribe_to_bet_updates()
        return self

    async def __aexit__(self, *args, **kwargs):
        self.websocket.close()

    async def send(
        self,
        message: dict,
        log_msg: str = None,
        register_fn: Optional[Callable] = None,
        register_kwargs: Optional[Dict] = None,
    ) -> int:
        if "id" not in message:
            self.msg_num += 1
            message["id"] = str(self.msg_num)
        if log_msg:
            logger.info(f"[WS][{self.msg_num}] > {log_msg}")
        if register_fn:
            self.register.add(self.msg_num, register_fn, register_kwargs)
        self.websocket.send(json.dumps(message))
        return self.msg_num

    @break_after(1)
    def recv(self):
        return self.websocket.recv()

    async def receive(self):
        return self.websocket.recv()

    async def stop(self, idx: int):
        await self.send(
            {"id": str(idx), "type": "stop"},
            # log_msg="Stop",
        )

    async def init_conn(self):
        await self.send(get_init_payload(self.account_id), log_msg="Init")

    async def get_player_id(self):
        await self.send(
            get_player_id_payload(),
            log_msg="Get player_id",
            register_fn=parse_player_id,
        )

    async def subscribe_to_bet_updates(self):
        await self.send(
            update_bet.get_payload(),
            log_msg="Subscribe to bet updates",
            register_fn=functools.partial(update_bet.handle_resp, account_id=self.account_id)
        )

    async def handle_complete(self, idx: int):
        """Remove the idx from the register."""
        self.register.remove(idx)

    async def handle_all_messages(self):
        """Handle all messages."""
        await asyncio.sleep(2)

        try:
            while True:
                msg = self.recv()
                if msg:
                    await self.on_message(msg)
                else:
                    return
        except TimeoutException:
            return

    async def _wait_for_message_id(self, idx: int) -> dict:
        """Wait for a specific message."""
        while True:
            if idx in self.msg_todo:
                return self.msg_todo.pop(idx)
            msg = await self.receive()
            msg_json = json.loads(msg)
            if msg_json.get("id", "0") != str(idx):
                await self.on_message(msg)
                continue
            return msg_json

    async def on_message(self, message: str):
        """Handle a generic response by checking the message id and type."""
        msg_json = json.loads(message)
        msg_type = msg_json["type"]
        idx = int(msg_json.get("id", "0"))
        if msg_type == "complete":
            # logger.info(f"[WS-{self.account_id}][{idx}] < {msg_type}")
            return await self.handle_complete(idx)
        if msg_type in ["connection_ack", "ka", "bannerZones", "categorizer"]:
            # logger.info(f"[WS-{self.account_id}][{idx}] < {msg_type}")
            return

        # Check if we have a function registered for this id
        if self.register.has_idx(idx):
            return await self.register(idx, resp=msg_json)

        logger.warning(yellow(f"[WS-{self.account_id}][{idx}] < Unknown message handling, type='{msg_type}', {message[:100]}"))
        self.msg_todo[idx] = msg_json

    async def scrape_games(self):
        """Scrape games for all sports."""
        offset = 0
        total_games = 1
        with get_session() as session:
            while offset < total_games:
                msg_idx = await self.send(
                    scrape_games.get_payload(offset,),
                    log_msg=f"Get games - offset={offset}")
                await asyncio.sleep(0.5)

                msg_json = await self._wait_for_message_id(msg_idx)
                total_games = await scrape_games.handle_resp(msg_json, session, offset=offset)
                offset += 50

    async def scrape_lines(
        self,
        session: Session,
        event: Event,
        commit: bool = False,
        **kwargs,
    ) -> List[Line]:
        """Scrape lines for an event.

        To scrape lines, you first have to get available markets.
        Then query the lines for those markets.
        """
        if event.bw_id is None:
            return
        msg_idx = await self.send(
            scrape_lines.get_payload(event.bw_id),
            # log_msg=f"Get lines for event={event.bw_id}",
        )
        await asyncio.sleep(0.5)

        msg_json = await self._wait_for_message_id(msg_idx)
        # Stop the subscription after getting data
        await self.stop(msg_idx)

        return await scrape_lines.handle_resp(msg_json, session, event, commit=commit, **kwargs)

    async def find_event_lines(
        self,
        session: Session,
        event: Event,
        alert: PodAlert,
        only_return_profitable: bool = False,
        commit: bool = False,
    ):
        output = []
        if not self.conf.IS_ACTIVE or not self.conf.IS_BETTING_ACTIVE:
            return output
        lines = await self.scrape_lines(session, event, commit=commit)
        # if check all lines
        all_alerts = await pod_scraper.get_event_data(alert.pod_event_id)
        for alt_alert in all_alerts:
            matches = get_matching_lines(lines, alt_alert, logger, only_return_profitable, print_alert=False)
            output.extend([(match, alt_alert) for match in matches])
        # output.extend(get_matching_lines(lines, alert, logger, only_return_profitable))
        # Sort by EV
        output = sorted(
            output, key=lambda x: odds.compute_ev_profit(int(x[0].last_odds), int(x[1].no_vig_price)), reverse=True
        )
        return output

    async def get_max_bet_amount(self, line: Line) -> tuple[float, float]:
        current_balance = await bw.get_balance()
        if current_balance < self.conf.MIN_BET_AMOUNT:
            return 0.0, 0.0

        msg_idx = await self.send(
            restrictions.get_payload(
                line.event.bw_id,
                line.game_id,  # This is market_id for bw
                line.outcome_id,  # This is odds_id for bw
                line.price_id,  # This is the decimal odds as a str
            ),
            log_msg=f"Get max bet for line={line}"
        )
        await asyncio.sleep(0.5)
        msg_json = await self._wait_for_message_id(msg_idx)
        max_bet_allowed = await restrictions.handle_resp(msg_json, self.account_id)
        return (
            min(round(min(float(max_bet_allowed), current_balance), 2), self.conf.MAX_BET),
            max_bet_allowed
        )

    async def place_bet(
        self,
        session: Session,
        line: Line,
        alert: PodAlert = None,
        amount: float = 1.0,
        force: bool = False,
        **kwargs,
    ) -> Optional[Bet]:
        """Place a bet."""
        amount *= self.conf.BET_MULTIPLIER
        global _LAST_BET_TIME
        last_bet_time = _LAST_BET_TIME.get(self.account_id, 0)
        if not self.conf.IS_BETTING_ACTIVE:
            logger.info("BetWhale bet is not active. Skipping.")
            return
        # First check if bet exists
        existing_bet = Bet.get_by_line_id(session, line, include_outcome_id=True, account_id=self.account_id)
        if not force and existing_bet:
            logger.info(f"Bet already exists for line {line.game_id}-{line.outcome_id} - {existing_bet}")
            return
        if time.time() - last_bet_time < self.conf.BET_TIMEOUT:
            logger.info(
                f"Another bet was placed too recently {time.time() - last_bet_time:.1f}s/{self.conf.BET_TIMEOUT}s"
            )
            return

        session.add(line)
        session.commit()
        session.refresh(line)
        if amount < self.conf.MIN_BET_AMOUNT:
            logger.info(f"Bet amount too low: {amount}")
            amount = self.conf.MIN_BET_AMOUNT

        if line.last_odds < self.conf.MIN_ODDS:
            logger.info(f"Odds too low: {line.last_odds} < {self.conf.MIN_ODDS}. Skipping.")
            return

        max_amount, line_max_bet = await self.get_max_bet_amount(line)

        if amount > max_amount:
            logger.info(f"Bet amount (${amount}) too high. Betting max allowed: ${max_amount}")
            amount = max_amount
        elif _ALWAYS_MAX_BET:
            amount = max_amount
        else:
            old_amount = amount
            amount = round_amount(amount)
            logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")

        if amount < self.conf.MIN_BET_AMOUNT:
            logger.info(f"Bet amount too low: {amount}. skipping.")
            return

        book_id = Book.get_id_by_name(session, bw.SITE_NAME)
        new_bet = Bet(
            book_id=book_id,
            event_id=line.event_id,
            line_id=line.id,
            alert_id=alert.id if alert else 0,
            bet_amount=amount,
            to_win=odds.compute_win_amount(amount, line.last_odds),
            odds=line.last_odds,
            account_id=self.account_id,
            max_bet=line_max_bet,
        )
        # Place bet
        msg_idx = await self.send(
            place_bet.get_payload(
                amount,
                line.event.bw_id,
                line.game_id,  # This is market_id for bw
                line.outcome_id,  # This is odds_id for bw
                line.price_id,  # This is the decimal odds as a str
            ),
            log_msg=f"Placing bet with amount {amount}",
        )
        _LAST_BET_TIME[self.account_id] = time.time()
        session.add(new_bet)
        session.commit()
        session.refresh(new_bet)
        await asyncio.sleep(0.5)
        msg_json = await self._wait_for_message_id(msg_idx)
        bet_id, bet_status, decline_reason = await place_bet.handle_resp(msg_json, self.account_id)
        new_bet.bet_id = bet_id
        new_bet.status = bet_status
        if not new_bet.bet_id:
            logger.error(red(f"Failed to place bet: {bet_status} - {decline_reason}"))
            new_bet.status = bet_status
            new_bet.fail_reason = json.dumps(decline_reason)
            session.commit()
            session.refresh(new_bet)
            return new_bet
        new_bet.status = "SUCCESS"
        session.commit()
        session.refresh(new_bet)

        logger.info(cyan(f"Bet placed: {new_bet}"))
        return new_bet

    async def update_bets_from_txns(self, offset: int = 0, limit: int = 50, n_pages: int = 3):
        for i in range(n_pages):
            msg_idx = await self.send(
                txn_history.get_payload(offset=offset, limit=limit),
                log_msg=f"Get txns page {i}",
            )
            await asyncio.sleep(0.5)
            msg_json = await self._wait_for_message_id(msg_idx)
            with get_session() as session:
                await txn_history.handle_resp(msg_json, session)
            offset += limit


async def main(session, event: Event):
    async with BetWhaleWebSocket(account_id=conf.BetWhale.ACCOUNT_ID) as ws:
        lines = await ws.scrape_lines(session, event, commit=False)
        print(len(lines))
        # Test getting max bet
        max_bet, max_bet_allowed = await ws.get_max_bet_amount(lines[1])
        print(f"Max bet: ${max_bet} / ${max_bet_allowed} - {lines[1]}")


async def scrape_all_games():
    async with BetWhaleWebSocket(account_id=conf.BetWhale.ACCOUNT_ID) as ws:
        await ws.scrape_games()


async def run_txns(n_pages: int = 3, account_id: int = conf.BetWhale.ACCOUNT_ID):
    async with BetWhaleWebSocket(account_id=account_id) as ws:
        await ws.update_bets_from_txns(n_pages=n_pages)


if __name__ == "__main__":
    import datetime as dt
    match_name = sys.argv[1]
    try:
        commit = sys.argv[2] == "commit"
    except IndexError:
        commit = False
    if match_name == "scrape":
        asyncio.get_event_loop().run_until_complete(scrape_all_games())
    elif match_name == "txns":
        asyncio.get_event_loop().run_until_complete(run_txns(30))
    else:
        # find events matching name and get lines
        conf.PRINT_ALL_LINES = True
        print(f"Match name: {match_name}")
        with get_session() as sess:
            events = sess.query(Event).filter(
                Event.name.ilike(f"%{match_name}%"),
                Event.betwhale_link.isnot(None),
                Event.start_date > dt.datetime.utcnow(),
            ).all()
            for event in events:
                print(event)
                asyncio.get_event_loop().run_until_complete(main(sess, event))
