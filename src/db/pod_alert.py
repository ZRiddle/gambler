"""
Response looks like this:
{
    "id": "1707179114734-0",
    "sportId": "3",
    "minDropPercent": "6",
    "timeIntervalMs": "30000",
    "maxTimeToMatchStartMs": "345600000",
    "lowerBoundOdds": "1",
    "upperBoundOdds": "8.5",
    "nickname": "Basketball",
    "includeMoneyline": "1",
    "includeSpreads": "1",
    "includeTotals": "1",
    "percentageChange": "7.6649746192893415",
    "changeFrom": "1.97",
    "changeTo": "1.819",
    "eventId": "1584961825",
    "periodNumber": "0",
    "lineType": "total",
    "points": "142",
    "outcome": "over",
    "timestamp": "1707179114692",
    "leagueName": "NCAA",
    "home": "Nicholls State",
    "away": "Northwestern State",
    "noVigPrice": "1.9528548978522786",
    "starts": "1707179400000",
},
"""
import datetime as dt
from typing import List

from sqlalchemy import Column, DateTime, Integer, String, Float, ForeignKey, text
from sqlalchemy.orm import relationship, backref

from src.bet.utils import red, yellow
from src.db import Base, BaseMixin, Sport
from src import leagues, utils, const
from src.utils import odds

_BET_LIMIT_QRY = """
with t1 as (
    select pod_event_id, max(pod_id) max_pod_id, max(id) max_id
    from pod_alert
    where pod_id is not null
        and game_start_timestamp/1000 >= cast(strftime('%s', CURRENT_TIMESTAMP) as integer)
    group by pod_event_id
)
select distinct max_id
from pod_alert p left join t1 on p.pod_event_id = t1.pod_event_id
where bet_limit >= {min_bet_limit}
    and game_start_timestamp/1000 >= cast(strftime('%s', CURRENT_TIMESTAMP) as integer)
order by game_start_timestamp
"""


class PodAlert(Base, BaseMixin):
    """POD Alert table."""
    __tablename__ = "pod_alert"

    id = Column(Integer, primary_key=True)
    pod_id = Column(String)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship(
        "Sport",
        backref=backref("alerts", uselist=True),
        lazy=True,
    )
    timestamp = Column(Integer)
    game_start_timestamp = Column(Integer)
    time_to_game_seconds = Column(Integer)
    league = Column(String)
    event_name = Column(String)
    perc_change = Column(Float)
    change_from = Column(Integer)
    change_to = Column(Integer)
    period = Column(String)
    market = Column(String)
    points = Column(String)
    outcome = Column(String)
    no_vig_price = Column(Integer)
    pod_event_id = Column(Integer)
    bet_limit = Column(Integer)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    @classmethod
    def get_recent_alerts(cls, session, limit: int = 100) -> List["PodAlert"]:
        """Get recent alerts."""
        return (
            session.query(cls).filter(
                cls.game_start_timestamp > int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
            ).order_by(cls.id.desc())
            .limit(limit)
            .all()
        )

    @classmethod
    def get_last_id(cls, session):
        """Get the last pod id."""
        last_pod = session.query(cls).filter(cls.pod_id.isnot(None)).order_by(cls.id.desc()).first()
        return last_pod.pod_id if last_pod else None

    @classmethod
    def get_by_id(cls, session, pod_id):
        """Get pod alert by id."""
        return session.query(cls).filter(cls.pod_id == pod_id).first()

    @classmethod
    def get_alerts_by_bet_limit(cls, session, min_bet_limit: int = 2000) -> List["PodAlert"]:
        """Get alerts by bet limit."""
        alert_ids = [
            x[0] for x in session.execute(text(_BET_LIMIT_QRY.format(min_bet_limit=min_bet_limit))).all()
        ]
        return session.query(PodAlert).filter(PodAlert.id.in_(alert_ids)).all()

    @classmethod
    def create_from_dict(cls, session, alert: dict):
        """Create a pod alert from a dict."""
        sport_name = alert["nickname"]
        if "test" in sport_name.lower():
            # skip test alerts
            return
        if "- Opening Line" in sport_name:
            # skip opening lines
            sport_name = sport_name.replace(" - Opening Line", "")
            return
        sport_id = session.query(Sport).filter(Sport.name == sport_name).first().id
        sport = leagues.Sport(sport_name.upper())
        outcome = alert["outcome"].capitalize()
        market_name = alert["lineType"].title().replace("Money_Line", "MoneyLine")
        if "(Corners)" in alert['home']:
            if alert["lineType"] == "total":
                market_name = const.Market.CORNERS_TOTAL
            elif alert["lineType"] == "spread":
                market_name = const.Market.CORNERS_SPREAD
            elif alert["lineType"] == "money_line":
                market_name = const.Market.CORNERS_MONEYLINE
            else:
                print(yellow(f"Unknown market type: {alert['home']} - {alert['lineType']}"))
        if "(Shots On Goal)" in alert['home']:
            if alert["lineType"] == "total":
                market_name = const.Market.TOTAL_SHOTS_ON_GOAL
            elif alert["lineType"] == "spread":
                market_name = const.Market.SPREAD_SHOTS_ON_GOAL
            else:
                print(yellow(f"Unknown market type: {alert['home']} - {alert['lineType']}"))
        if "(Bookings)" in alert['home']:
            if alert["lineType"] == "total":
                market_name = const.Market.BOOKINGS_TOTAL
            elif alert["lineType"] == "spread":
                market_name = const.Market.BOOKINGS_SPREAD
            elif alert["lineType"] == "money_line":
                market_name = const.Market.BOOKINGS_MONEYLINE
            else:
                print(yellow(f"Unknown market type: {alert['home']} - {alert['lineType']}"))
        if "(Hits+Runs+Errors)" in alert['home']:
            if alert["lineType"] == "total":
                market_name = const.Market.TOTAL_HRE
            else:
                print(yellow(f"Unknown market type: {alert['home']} - {alert['lineType']}"))
        if sport == leagues.Sport.VOLLEYBALL:
            if "(Points)" not in alert['home']:
                # Default for VolleyBall is Set spread and total.
                if alert["lineType"] == "spread":
                    market_name = const.Market.SET_SPREAD
                elif alert["lineType"] == "total":
                    market_name = const.Market.SET_TOTAL
        if sport == leagues.Sport.TENNIS:
            if "(Games)" not in alert['home']:
                # Default for Tennis is Set spread and total.
                if alert["lineType"] == "spread":
                    market_name = const.Market.SET_SPREAD
                elif alert["lineType"] == "total":
                    market_name = const.Market.SET_TOTAL
        if alert['noVigPrice']:
            no_vig = odds.guess_odds_type_to_american(alert['noVigPrice'])
        else:
            no_vig = 0
        if outcome.lower() == "away":
            outcome = utils.clean_name(alert['away'], sport)
        elif outcome.lower() == "home":
            outcome = utils.clean_name(alert['home'], sport)
        elif outcome.lower() in ["over", "under"]:
            outcome = outcome.capitalize()
        league_name = utils.clean_league_name(alert["leagueName"])
        # print(f"period={alert['periodNumber']}")
        points_value = float(alert["points"] or 0)
        # Away Spread has flipped points
        if alert["outcome"].lower() == "away" and "Spread" in market_name:
            points_value = -1 * points_value
        pod_alert = cls(
            pod_id=alert["id"],
            sport_id=sport_id,
            timestamp=int(alert["timestamp"]),
            game_start_timestamp=int(alert["starts"] or alert["timestamp"]),
            time_to_game_seconds=int(int(alert["starts"] or alert["timestamp"])/1000 - int(alert["timestamp"])/1000),
            league=league_name,
            event_name=utils.clean_event_name(f"{alert['home']} vs {alert['away']}", sport),
            perc_change=alert["percentageChange"] or 0,
            change_from=odds.guess_odds_type_to_american(alert["changeFrom"] or 100),
            change_to=odds.guess_odds_type_to_american(alert["changeTo"] or 100),
            period=get_period(alert["periodNumber"] or "0", sport, league_name),
            market=market_name,
            points=points_value,
            outcome=outcome,
            no_vig_price=no_vig,
            pod_event_id=alert["eventId"],
        )
        session.add(pod_alert)
        session.commit()
        session.refresh(pod_alert)
        return pod_alert

    def __repr__(self):
        if self.sport:
            sport_name = self.sport.name + "|"
        else:
            sport_name = str(self.sport_id) + "|"
        return (
            f"<Alert({sport_name}{self.league}|{self.event_name}|"
            f"{self.perc_change:.2f}%|{self.period}|{self.market}|{self.outcome}|"
            f"{self.points}|{self.no_vig_price})>"
        )


def get_period(period: str, sport: leagues.Sport, league: str = "") -> str:
    """Get the period."""
    period = str(period)
    if period == "0":
        if sport == leagues.Sport.SOCCER:
            return "Reg"
        return "Game"
    if period == "6":
        return "Reg"
    # Hockey 1,2,3 are periods
    # Tennis and Volleyball, 1,2,3 are set
    if sport in [leagues.Sport.HOCKEY, leagues.Sport.TENNIS, leagues.Sport.VOLLEYBALL]:
        if period in ["1", "2", "3"]:
            return f"P{period}"
        print(red(f"Warning - Unknown period: {period}"))
    # Soccer, Basketball, Baseball have 1H, 2H
    # Basketball, Baseball has Q1, Q2, ...
    if period == "1":
        return "1H"
    if period == "2":
        return "2H"
    if period == "3":
        return "Q1"
    if period == "4":
        return "Q2"
    if period == "5":
        return "Q3"
    if period == "8":
        return "Qual"
    if period == "39":
        return "WinFnl"
    print(red(f"Warning - Unknown period: {period}"))
    return period
