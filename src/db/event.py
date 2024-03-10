import datetime as dt
from sqlalchemy import Column, DateTime, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship, backref

from src.db import Base, BaseMixin, logger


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
        start_date = kwargs.get("start_date")
        # Round to nearest 15 minute
        if start_date.minute % 15:
            start_date = start_date.replace(second=0, microsecond=0)
            # > 45m, round up
            if start_date.minute > 45:
                start_date = start_date + dt.timedelta(minutes=60 - start_date.minute)
            elif start_date.minute > 30:
                start_date = start_date.replace(minute=45)
            elif start_date.minute > 15:
                start_date = start_date.replace(minute=30)
            elif start_date.minute > 0:
                start_date = start_date.replace(minute=15)
            kwargs["start_date"] = start_date
        instance = session.query(cls).filter_by(**kwargs).first()
        if instance:
            return instance
        # Also try switching team1 and team2
        instance = session.query(cls).filter_by(
            start_date=kwargs.get("start_date"),
            sport_id=kwargs.get("sport_id"),
            team1_id=kwargs["team2_id"],
            team2_id=kwargs["team1_id"],
        ).first()
        if instance:
            return instance

        if verbose:
            logger.info(f"Creating new {cls.__name__} with {kwargs}")
        instance = cls(**kwargs)
        session.add(instance)
        if commit:
            session.commit()
        return instance

    def __repr__(self):
        sport = self.sport_id
        if self.sport:
            sport = self.sport.name
        return f"<Event({sport}|{self.name}|{self.start_date})>"
