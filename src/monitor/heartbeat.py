"""Health monitoring heartbeat service."""
import asyncio
import datetime as dt
from typing import Callable, Awaitable

from sqlalchemy import Column, DateTime, String, Boolean, Integer

from src.db import Base, get_session
from src.utils.gm_logging import setup_logging

logger = setup_logging(__name__)


class ServiceHealth(Base):
    """Service health status tracking."""
    __tablename__ = "service_health"
    
    id = Column(Integer, primary_key=True)
    service = Column(String, nullable=False)
    ts = Column(DateTime, default=dt.datetime.utcnow)
    ok = Column(Boolean, nullable=False)


async def heartbeat(name: str, check_fn: Callable[[], Awaitable[bool]]) -> None:
    """Monitor service health with periodic heartbeats.
    
    Args:
        name: Service name identifier
        check_fn: Async function that returns True if service is healthy
    """
    while True:
        try:
            is_ok = await check_fn()
            
            session = get_session()
            try:
                health = ServiceHealth(
                    service=name,
                    ts=dt.datetime.utcnow(),
                    ok=is_ok
                )
                session.add(health)
                session.commit()
                
                if not is_ok:
                    logger.warning(f"Service {name} health check failed")
                else:
                    logger.debug(f"Service {name} is healthy")
                    
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"Heartbeat error for {name}: {e}")
            
        await asyncio.sleep(30)