import datetime as dt
from sqlalchemy import Column, DateTime, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin, logger
from src.utils import clean_league_name


class Event(Base, BaseMixin):
    """Events table."""
    __tablename__ = "event"

    id = Column(Integer, primary_key=True)
    start_date = Column(DateTime)
    sport_id = Column(Integer, ForeignKey("sport.id"))
    sport = relationship(
        "Sport",
        backref=backref("events", uselist=True),
        lazy=True,
    )
    league = Column(String)
    name = Column(String)
    team1_id = Column(Integer, ForeignKey("team.id"))
    team2_id = Column(Integer, ForeignKey("team.id"))
    bovada_link = Column(String)
    betonline_link = Column(String)
    betus_link = Column(String)
    everygame_link = Column(String)
    nitro_link = Column(String)
    betwhale_link = Column(String)
    sbetting_link = Column(String)
    betnow_link = Column(String)
    busr_link = Column(String)
    global_id = Column(Integer, nullable=True)
    bw_id = Column(String, nullable=True)
    bovada_event_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    @classmethod
    def get_or_create(cls, session, commit: bool = False, verbose: bool = False, **kwargs):
        """Get or create a model instance.

        Args:
            session: SQLAlchemy session
            commit: Whether to commit the session
            verbose: Whether to print verbose output
            **kwargs: Model attributes
        """
        # Fix league name
        if kwargs.get("league"):
            kwargs["league"] = clean_league_name(kwargs["league"])
        start_date = kwargs.get("start_date")
        start_date = start_date.replace(second=0, microsecond=0)
        # Round to nearest 15 minute
        if start_date.minute % 15:
            # special NBA times for betonline and everygame
            if kwargs.get("sport_id") == 3 and start_date.minute == 10:
                start_date = start_date.replace(minute=0)
            elif kwargs.get("sport_id") == 3 and start_date.minute == 40:
                start_date = start_date.replace(minute=30)
            # Special Hockey times for betonline and everygame
            elif start_date.minute in (1, 7, 8):
                start_date = start_date.replace(minute=0)
            elif start_date.minute == (31, 37, 38):
                start_date = start_date.replace(minute=30)
            # > 45m, round up
            elif start_date.minute > 45:
                start_date = start_date + dt.timedelta(minutes=60 - start_date.minute)
            elif start_date.minute > 30:
                start_date = start_date.replace(minute=45)
            elif start_date.minute > 15:
                start_date = start_date.replace(minute=30)
            elif start_date.minute > 0:
                start_date = start_date.replace(minute=15)
        kwargs["start_date"] = start_date
        start_date_m30 = start_date - dt.timedelta(minutes=31)
        start_date_p30 = start_date + dt.timedelta(minutes=31)
        # First try to get by bw id if it exists
        if kwargs.get("bw_id"):
            instance = session.query(cls).filter_by(bw_id=kwargs["bw_id"]).first()
            if instance:
                # Update the start date in case it changed,
                #  but keep everything else the same.
                #  and commit if needed
                instance.start_date = kwargs["start_date"]
                if commit:
                    session.commit()
                return instance
        # Then try to get by bovada id if it exists
        if kwargs.get("bovada_event_id"):
            instance = session.query(cls).filter_by(bovada_event_id=kwargs["bovada_event_id"]).first()
            if instance:
                # Update the start date in case it changed,
                #  but keep everything else the same.
                #  and commit if needed
                instance.start_date = kwargs["start_date"]
                if commit:
                    session.commit()
                return instance
        instance = session.query(cls).filter(
            cls.start_date.between(start_date_m30, start_date_p30),
            cls.sport_id == kwargs.get("sport_id"),
            cls.team1_id == kwargs["team1_id"],
            cls.team2_id == kwargs["team2_id"],
            # If there is one with a bw id or bovada_event_id, use that one
        ).order_by(cls.bw_id.desc(), cls.bovada_event_id.desc()).first()
        if instance:
            if kwargs.get("bw_id"):
                instance.bw_id = kwargs["bw_id"]
            if kwargs.get("bovada_event_id"):
                instance.bovada_event_id = kwargs["bovada_event_id"]
            return instance

        # Also try switching team1 and team2
        instance = session.query(cls).filter(
            cls.start_date.between(start_date_m30, start_date_p30),
            cls.sport_id == kwargs.get("sport_id"),
            cls.team1_id == kwargs["team2_id"],
            cls.team2_id == kwargs["team1_id"],
            # If there is one with a bw id, use that one
        ).order_by(cls.bw_id.desc(), cls.bovada_event_id.desc()).first()
        if instance:
            if kwargs.get("bw_id"):
                instance.bw_id = kwargs["bw_id"]
            if kwargs.get("bovada_event_id"):
                instance.bovada_event_id = kwargs["bovada_event_id"]
            return instance

        # No instance found, create a new one
        if verbose:
            logger.info(f"Creating new {cls.__name__} with {kwargs}")
        instance = cls(**kwargs)
        session.add(instance)
        if commit:
            session.commit()
            session.refresh(instance)
        return instance

    def __repr__(self):
        sport = self.sport_id
        try:
            if self.sport:
                sport = self.sport.name
        except:
            pass
        return f"<Event({sport}|{self.league}|{self.name}|{self.start_date})>"
