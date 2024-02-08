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
from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship, backref

from src import leagues, utils
from src.db import Base, BaseMixin, Sport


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
    change_from = Column(Float)
    change_to = Column(Float)
    period = Column(String)
    market = Column(String)
    points = Column(String)
    outcome = Column(String)
    no_vig_price = Column(Float)

    @classmethod
    def get_last_id(cls, session):
        """Get the last pod id."""
        last_pod = session.query(cls).order_by(cls.id.desc()).first()
        return last_pod.pod_id if last_pod else None

    @classmethod
    def get_by_id(cls, session, pod_id):
        """Get pod alert by id."""
        return session.query(cls).filter(cls.pod_id == pod_id).first()

    @classmethod
    def create_from_dict(cls, session, alert):
        """Create a pod alert from a dict."""
        sport_name = alert["nickname"]
        sport_id = session.query(Sport).filter(Sport.name == sport_name).first().id
        sport = leagues.Sport(sport_name.upper())
        outcome = alert["outcome"]
        if outcome == "away":
            outcome = alert['away']
        elif outcome == "home":
            outcome = alert['home']
        elif outcome in ["over", "under"]:
            outcome = outcome.capitalize()
        pod_alert = cls(
            pod_id=alert["id"],
            sport_id=sport_id,
            timestamp=int(alert["timestamp"]),
            game_start_timestamp=alert["starts"],
            time_to_game_seconds=int(int(alert["starts"])/1000 - int(alert["timestamp"])/1000),
            league=alert["leagueName"],
            event_name=utils.clean_event_name(f"{alert['home']} vs {alert['away']}", sport),
            perc_change=alert["percentageChange"],
            change_from=alert["changeFrom"],
            change_to=alert["changeTo"],
            period=alert["periodNumber"],
            market=alert["lineType"].capitalize(),
            points=alert["points"],
            outcome=outcome,
            no_vig_price=alert["noVigPrice"],
        )
        session.add(pod_alert)
        session.commit()
        return pod_alert

    def __repr__(self):
        return f"<Alert({self.sport.name}|{self.league}|{self.event_name}|{self.perc_change:.2f}%)>"
