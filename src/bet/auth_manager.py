#!/usr/bin/env python3
"""
Auth Token Manager - Simplifies authentication token management for all sportsbooks.

This module provides:
1. Browser automation to fetch auth tokens
2. Secure storage of tokens
3. Validation and refresh capabilities
"""

import json
import os
import time
import datetime as dt
from pathlib import Path
from typing import Dict, Optional, Any
from dataclasses import dataclass, asdict

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

from src.utils.gm_logging import setup_logging
from src.global_config import config

logger = setup_logging(__name__)


@dataclass
class AuthToken:
    """Represents an authentication token."""
    token: str
    expires_at: Optional[str] = None
    refresh_token: Optional[str] = None
    cookies: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: str = None
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = dt.datetime.utcnow().isoformat()
    
    def is_expired(self) -> bool:
        """Check if token is expired."""
        if not self.expires_at:
            return False
        expires = dt.datetime.fromisoformat(self.expires_at)
        return dt.datetime.utcnow() > expires
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AuthToken':
        """Create from dictionary."""
        return cls(**data)


class AuthManager:
    """Manages authentication tokens for all sportsbooks."""
    
    def __init__(self):
        from src.const import TOKEN_DIR
        self.base_path = Path.home() / ".gambler" / "auth"
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.legacy_path = Path(TOKEN_DIR)

    def get_token_path(self, book_name: str, legacy: bool = False) -> Path:
        """Get path to token file."""
        if legacy:
            return self.legacy_path / f".{book_name.lower()}_auth_token"
        return self.base_path / f"{book_name.lower()}.json"
    
    def load_token(self, book_name: str) -> Optional[AuthToken]:
        """Load authentication token for a book."""
        # Try new path first
        new_path = self.get_token_path(book_name)
        if new_path.exists():
            try:
                with open(new_path, 'r') as f:
                    data = json.load(f)
                    return AuthToken.from_dict(data)
            except Exception as e:
                logger.error(f"Failed to load token from {new_path}: {e}")
        
        # Fall back to legacy path
        legacy_path = self.get_token_path(book_name, legacy=True)
        if legacy_path.exists():
            try:
                with open(legacy_path, 'r') as f:
                    content = f.read().strip()
                    if content:
                        # Try to parse as JSON first
                        try:
                            data = json.loads(content)
                            if isinstance(data, dict):
                                return AuthToken.from_dict(data)
                            else:
                                return AuthToken(token=content)
                        except:
                            # Plain text token
                            return AuthToken(token=content)
            except Exception as e:
                logger.error(f"Failed to load legacy token from {legacy_path}: {e}")
        
        return None
    
    def save_token(self, book_name: str, token: AuthToken):
        """Save authentication token for a book."""
        path = self.get_token_path(book_name)
        try:
            with open(path, 'w') as f:
                json.dump(token.to_dict(), f, indent=2)
            logger.info(f"Saved token for {book_name} to {path}")
            
            # Also update legacy file for backward compatibility
            legacy_path = self.get_token_path(book_name, legacy=True)
            with open(legacy_path, 'w') as f:
                if book_name == "betonline":
                    # BetOnline expects JSON format
                    f.write(json.dumps(token.to_dict()))
                else:
                    # Others expect plain token
                    f.write(token.token)
                    
        except Exception as e:
            logger.error(f"Failed to save token for {book_name}: {e}")
            raise
    
    def fetch_token_interactive(self, book_name: str) -> Optional[AuthToken]:
        """
        Fetch auth token interactively using Selenium.
        Opens browser, waits for user to login, then extracts token.
        """
        book_config = config.get(f"books.{book_name.lower()}")
        if not book_config:
            logger.error(f"No configuration found for {book_name}")
            return None
        
        login_config = book_config.get("login", {})
        if not login_config:
            logger.error(f"No login configuration found for {book_name}")
            return None
        
        logger.info(f"Starting interactive login for {book_name}")
        logger.info("Please login in the browser window that opens...")
        
        # Setup Chrome options
        options = Options()
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        driver = webdriver.Chrome(options=options)
        
        try:
            # Navigate to login page
            login_url = login_config.get("login_page", login_config.get("main_page"))
            driver.get(login_url)
            
            # Wait for user to login (check for cookie or title change)
            cookie_name = login_config.get("cookie_of_interest")
            title_contains = login_config.get("title_contains", "")
            
            logger.info("Waiting for login completion...")
            logger.info(f"Looking for cookie: {cookie_name}")
            
            # Wait up to 5 minutes for login
            wait = WebDriverWait(driver, 300)
            
            def login_complete(driver):
                # Check if cookie exists
                if cookie_name:
                    cookie = driver.get_cookie(cookie_name)
                    if cookie:
                        return True
                
                # Check title
                if title_contains and title_contains.lower() in driver.title.lower():
                    return True
                
                return False
            
            wait.until(login_complete)
            
            logger.info("Login detected! Extracting token...")
            
            # Extract token based on book type
            token_data = self._extract_token(driver, book_name, login_config)
            
            if token_data:
                logger.info(f"Successfully extracted token for {book_name}")
                return token_data
            else:
                logger.error(f"Failed to extract token for {book_name}")
                return None
                
        except Exception as e:
            logger.error(f"Error during interactive login: {e}")
            return None
        finally:
            driver.quit()
    
    def _extract_token(self, driver, book_name: str, login_config: dict) -> Optional[AuthToken]:
        """Extract authentication token from logged-in session."""
        book_name_lower = book_name.lower()
        
        if book_name_lower == "betonline":
            # BetOnline needs full token response from API
            # Navigate to a page that triggers token API call
            driver.get("https://www.betonline.ag/")
            time.sleep(3)
            
            # Get network logs to find token API response
            # For now, get cookies as fallback
            cookies = driver.get_cookies()
            cookie_dict = {c['name']: c['value'] for c in cookies}
            
            # Look for specific cookies
            token_data = {
                "token": cookie_dict.get("KEYCLOAK_IDENTITY", ""),
                "cookies": cookie_dict,
                "metadata": {
                    "url": driver.current_url,
                    "title": driver.title
                }
            }
            
            return AuthToken(**token_data)
            
        elif book_name_lower == "everygame":
            # EveryGame uses ASPXFORMSAUTH cookie
            cookie = driver.get_cookie(".ASPXFORMSAUTH")
            if cookie:
                return AuthToken(token=cookie['value'])
                
        elif book_name_lower == "bovada":
            # Bovada token extraction
            cookies = driver.get_cookies()
            cookie_dict = {c['name']: c['value'] for c in cookies}
            
            # Look for session token
            for cookie_name in ["session", "auth_token", "bovada_session"]:
                if cookie_name in cookie_dict:
                    return AuthToken(
                        token=cookie_dict[cookie_name],
                        cookies=cookie_dict
                    )
                    
        else:
            # Generic cookie extraction
            cookie_name = login_config.get("cookie_of_interest")
            if cookie_name:
                cookie = driver.get_cookie(cookie_name)
                if cookie:
                    return AuthToken(token=cookie['value'])
        
        # Fallback: save all cookies
        cookies = driver.get_cookies()
        if cookies:
            cookie_dict = {c['name']: c['value'] for c in cookies}
            return AuthToken(
                token=json.dumps(cookie_dict),
                cookies=cookie_dict
            )
        
        return None
    
    def validate_token(self, book_name: str) -> bool:
        """Validate if current token is still valid."""
        token = self.load_token(book_name)
        if not token:
            return False
        
        if token.is_expired():
            return False
        
        # TODO: Add book-specific validation logic
        # For now, assume token is valid if it exists and not expired
        return True
    
    def refresh_all_tokens(self):
        """Interactively refresh tokens for all active books."""
        active_books = []
        
        for book_name in ["bovada", "betonline", "betwhale", "everygame", "sbetting"]:
            book_config = config.get(f"books.{book_name}")
            if book_config and book_config.get("is_active"):
                active_books.append(book_name)
        
        logger.info(f"Found {len(active_books)} active books: {active_books}")
        
        for book_name in active_books:
            if not self.validate_token(book_name):
                logger.info(f"Token for {book_name} is invalid or missing")
                response = input(f"Fetch token for {book_name}? (y/n): ")
                
                if response.lower() == 'y':
                    token = self.fetch_token_interactive(book_name)
                    if token:
                        self.save_token(book_name, token)
                        logger.info(f"Successfully updated token for {book_name}")
                    else:
                        logger.error(f"Failed to fetch token for {book_name}")
            else:
                logger.info(f"Token for {book_name} is valid")


def main():
    """CLI interface for auth management."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Manage sportsbook authentication tokens")
    parser.add_argument("command", choices=["fetch", "validate", "refresh-all"],
                       help="Command to execute")
    parser.add_argument("--book", help="Specific book name (for fetch/validate)")
    
    args = parser.parse_args()
    
    manager = AuthManager()
    
    if args.command == "fetch":
        if not args.book:
            print("Error: --book required for fetch command")
            return
        
        token = manager.fetch_token_interactive(args.book)
        if token:
            manager.save_token(args.book, token)
            print(f"Successfully fetched and saved token for {args.book}")
        else:
            print(f"Failed to fetch token for {args.book}")
            
    elif args.command == "validate":
        if args.book:
            valid = manager.validate_token(args.book)
            print(f"Token for {args.book} is {'valid' if valid else 'invalid'}")
        else:
            # Validate all
            for book in ["bovada", "betonline", "betwhale", "everygame", "sbetting"]:
                valid = manager.validate_token(book)
                print(f"{book}: {'valid' if valid else 'invalid'}")
                
    elif args.command == "refresh-all":
        manager.refresh_all_tokens()


if __name__ == "__main__":
    main()