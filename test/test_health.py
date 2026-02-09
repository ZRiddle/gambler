"""Tests for health monitoring."""
import asyncio
import datetime as dt
import pytest
from unittest.mock import AsyncMock, patch

from src.monitor.heartbeat import heartbeat, ServiceHealth
from src.db import get_session, init_db


@pytest.fixture
def setup_db():
    """Setup test database."""
    init_db()
    yield
    # Cleanup handled by session rollback


@pytest.mark.asyncio
async def test_heartbeat_writes_health_status(setup_db):
    """Test that heartbeat writes health status to database."""
    # Mock check function that returns True
    check_fn = AsyncMock(return_value=True)
    
    # Run heartbeat once
    with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
        # Make sleep raise to exit loop after one iteration
        mock_sleep.side_effect = asyncio.CancelledError()
        
        try:
            await heartbeat("test_service", check_fn)
        except asyncio.CancelledError:
            pass
    
    # Verify health record was written
    session = get_session()
    health_record = session.query(ServiceHealth).filter_by(service="test_service").first()
    
    assert health_record is not None
    assert health_record.service == "test_service"
    assert health_record.ok is True
    assert isinstance(health_record.ts, dt.datetime)
    
    session.close()


@pytest.mark.asyncio
async def test_heartbeat_handles_check_failure(setup_db):
    """Test heartbeat handles when check function returns False."""
    # Mock check function that returns False
    check_fn = AsyncMock(return_value=False)
    
    # Run heartbeat once
    with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
        mock_sleep.side_effect = asyncio.CancelledError()
        
        try:
            await heartbeat("failing_service", check_fn)
        except asyncio.CancelledError:
            pass
    
    # Verify health record shows failure
    session = get_session()
    health_record = session.query(ServiceHealth).filter_by(service="failing_service").first()
    
    assert health_record is not None
    assert health_record.service == "failing_service"
    assert health_record.ok is False
    
    session.close()


@pytest.mark.asyncio
async def test_heartbeat_handles_check_exception(setup_db):
    """Test heartbeat handles exceptions from check function."""
    # Mock check function that raises exception
    check_fn = AsyncMock(side_effect=Exception("Check failed"))
    
    # Run heartbeat once
    with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
        mock_sleep.side_effect = asyncio.CancelledError()
        
        try:
            await heartbeat("error_service", check_fn)
        except asyncio.CancelledError:
            pass
    
    # Should not crash, but no record written due to exception
    session = get_session()
    health_record = session.query(ServiceHealth).filter_by(service="error_service").first()
    
    # No record should be written when check raises
    assert health_record is None
    
    session.close()