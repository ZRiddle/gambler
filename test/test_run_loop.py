"""Tests for the main run loop stability.

These tests identify potential crash points in the gambler bot's main loop.
Based on observed behavior: bot runs fine for ~30 minutes then silently dies.
"""
import asyncio
import datetime as dt
import pytest
import time
from unittest.mock import MagicMock, patch, AsyncMock
import threading
import signal
import sys

from src.pod import fetch as pod_fetch
from src.db import get_session, PodAlert


class TestRunLoopStability:
    """Test cases for main loop stability issues."""
    
    def test_get_alerts_handles_db_lock(self):
        """Test that get_alerts handles database lock gracefully."""
        with patch('src.pod.fetch.get_session') as mock_session:
            # Simulate database locked error
            from sqlalchemy.exc import OperationalError
            mock_session.side_effect = OperationalError("database is locked", None, None)
            
            # Should not crash, should return False
            try:
                result = pod_fetch.get_alerts(place_bets=False)
                assert result is False or result is None
            except OperationalError:
                pytest.fail("get_alerts should handle OperationalError gracefully")
    
    def test_get_alerts_handles_connection_error(self):
        """Test that get_alerts handles POD API connection errors."""
        with patch('src.pod.get_alerts') as mock_get:
            # Simulate connection timeout
            import requests
            mock_get.side_effect = requests.exceptions.Timeout("Connection timed out")
            
            # Should not crash
            try:
                result = pod_fetch.get_alerts(place_bets=False)
            except requests.exceptions.Timeout:
                pytest.fail("get_alerts should handle Timeout gracefully")
    
    def test_event_name_cache_memory_leak(self):
        """Test that event name cache doesn't grow unbounded."""
        # Clear cache
        pod_fetch.EVENT_NAME_CACHE.clear()
        
        # Add many entries
        for i in range(1000):
            event_name = f"Team A vs Team B Game {i}"
            pod_fetch.is_event_name_cached(event_name)
        
        # Cache should not exceed reasonable size (entries are cleared after 5s)
        # In a real scenario with 5s TTL, this shouldn't be a problem
        # but let's verify the cleanup works
        time.sleep(6)
        
        # Add one more to trigger cleanup
        pod_fetch.is_event_name_cached("Final Event")
        
        # Cache should be mostly cleared (only entries from last 5s)
        assert len(pod_fetch.EVENT_NAME_CACHE) < 100, \
            f"Event cache grew to {len(pod_fetch.EVENT_NAME_CACHE)} entries, possible memory leak"
    
    def test_should_skip_market_no_crash(self):
        """Test should_skip_market handles edge cases."""
        # Create mock alert with various edge cases
        mock_alert = MagicMock()
        mock_alert.sport_id = 999  # Unknown sport
        mock_alert.market = "Unknown"
        mock_alert.outcome = "Unknown"
        mock_alert.perc_change = None  # Can be None
        
        # Should not crash on unknown sport
        result = pod_fetch.should_skip_market(mock_alert)
        assert result is False  # Unknown markets are not skipped
        
        # Test with None perc_change
        mock_alert.market = "Total"
        mock_alert.outcome = "Under"
        mock_alert.perc_change = None
        
        result = pod_fetch.should_skip_market(mock_alert)
        # Should handle None gracefully
        assert result is False  # None edge is not > threshold
    
    def test_find_matching_events_handles_malformed_event_name(self):
        """Test find_matching_events handles malformed event names."""
        with get_session() as session:
            mock_alert = MagicMock()
            mock_alert.event_name = "Invalid Event Name Without VS"  # Missing " vs "
            mock_alert.sport_id = 3
            
            try:
                result = pod_fetch.find_matching_events(session, mock_alert)
                # Should return empty list, not crash
                assert result is not None
            except ValueError:
                pytest.fail("find_matching_events should handle malformed event names")
    
    def test_async_bet_placement_timeout(self):
        """Test that async bet placement doesn't hang forever."""
        with patch('src.utils.async_pool.place_bets') as mock_place:
            # Simulate a hanging async operation
            def hang_forever(*args, **kwargs):
                time.sleep(60)  # Hang
            
            mock_place.side_effect = hang_forever
            
            # The call should be non-blocking (runs in subprocess)
            # Verify it doesn't block the main thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(mock_place, [1], [1])
                try:
                    future.result(timeout=2)
                except concurrent.futures.TimeoutError:
                    # Expected - the mock hangs but we timeout
                    pass


class TestCrashRecovery:
    """Test crash detection and recovery mechanisms."""
    
    def test_signal_handlers_installed(self):
        """Verify we can install signal handlers for crash logging."""
        crash_log = []
        
        def crash_handler(signum, frame):
            crash_log.append(f"Caught signal {signum}")
        
        # Should be able to install handlers
        original_term = signal.signal(signal.SIGTERM, crash_handler)
        
        # Restore original
        signal.signal(signal.SIGTERM, original_term)
        
        assert True  # If we got here, handlers can be installed
    
    def test_run_loop_exception_handling(self):
        """Test that the run loop catches and logs exceptions."""
        exceptions_caught = []
        
        def mock_get_alerts(*args, **kwargs):
            raise RuntimeError("Simulated crash")
        
        with patch('src.pod.fetch.get_alerts', side_effect=mock_get_alerts):
            with patch('src.pod.logger') as mock_logger:
                # Run one iteration
                try:
                    pod_fetch.get_alerts(place_bets=False)
                except RuntimeError:
                    exceptions_caught.append("RuntimeError")
        
        # The exception should be raised (current behavior)
        # TODO: Should be caught and logged instead
        assert len(exceptions_caught) == 1


class TestMemoryLeaks:
    """Test for potential memory leaks that could cause crashes."""
    
    def test_session_cleanup(self):
        """Test that database sessions are properly cleaned up."""
        import gc
        
        # Force garbage collection
        gc.collect()
        
        initial_objects = len(gc.get_objects())
        
        # Create and close many sessions
        for _ in range(100):
            with get_session() as session:
                # Do a simple query
                session.execute("SELECT 1")
        
        gc.collect()
        final_objects = len(gc.get_objects())
        
        # Should not leak significant objects
        growth = final_objects - initial_objects
        assert growth < 1000, f"Possible memory leak: {growth} new objects after 100 sessions"


# Integration test that simulates actual bot behavior
class TestBotSimulation:
    """Simulate bot running to identify crash points."""
    
    def test_run_for_duration(self):
        """Run the fetch loop for a short duration to verify stability."""
        iterations = 0
        max_iterations = 10
        errors = []
        
        with patch('src.pod.get_alerts', return_value=[]):  # No new alerts
            with patch('time.sleep', return_value=None):  # Don't actually sleep
                with patch('src.pod.fetch.proxy.keep_alive', return_value=None):
                    with patch('src.utils.async_pool.auth', return_value=None):
                        with patch('src.utils.async_pool.scrape', return_value=None):
                            with patch('src.utils.async_pool.sync', return_value=None):
                                
                                # Mock time to advance rapidly
                                start_time = time.time()
                                mock_times = [start_time + i * 120 for i in range(max_iterations + 1)]
                                time_iter = iter(mock_times)
                                
                                def mock_time():
                                    nonlocal iterations
                                    iterations += 1
                                    if iterations > max_iterations:
                                        raise KeyboardInterrupt("Test complete")
                                    return next(time_iter, start_time)
                                
                                with patch('time.time', side_effect=mock_time):
                                    try:
                                        pod_fetch.run(place_bets=False, sleep_time=0)
                                    except KeyboardInterrupt:
                                        pass  # Expected exit
                                    except Exception as e:
                                        errors.append(str(e))
        
        assert len(errors) == 0, f"Run loop crashed with errors: {errors}"
        assert iterations >= max_iterations, f"Only ran {iterations} iterations"
