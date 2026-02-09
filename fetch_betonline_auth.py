#!/usr/bin/env python3
"""
BetOnline auth token fetcher using Selenium.
Captures the Keycloak token response during login.
"""

import json
import time
import re
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

AUTH_TOKEN_FILE = ".betonline_auth_token"
TOKEN_URL_PATTERN = "api/auth/realms/betonline/protocol/openid-connect/token"


def fetch_betonline_auth():
    """Fetch BetOnline auth token interactively."""
    print("=" * 60)
    print("BETONLINE AUTH TOKEN FETCHER")
    print("=" * 60)
    print("\nINSTRUCTIONS:")
    print("1. A Chrome window will open to BetOnline")
    print("2. Please login with your credentials")
    print("3. The script will capture the token automatically")
    print("4. If auto-capture fails, manual instructions provided")
    print("=" * 60)
    
    # Setup Chrome with performance logging
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    
    driver = webdriver.Chrome(options=options)
    
    try:
        # Go to BetOnline
        driver.get("https://www.betonline.ag")
        print("\n⏳ Waiting for login... Please login now.")
        print("   (Monitoring for token response...)\n")
        
        token_data = None
        start_time = time.time()
        max_wait = 300  # 5 minutes
        
        while time.time() - start_time < max_wait:
            try:
                logs = driver.get_log('performance')
                
                for log in logs:
                    try:
                        message = json.loads(log['message'])['message']
                        method = message.get('method', '')
                        
                        # Look for the token response
                        if method == 'Network.responseReceived':
                            url = message.get('params', {}).get('response', {}).get('url', '')
                            if TOKEN_URL_PATTERN in url:
                                request_id = message['params']['requestId']
                                print(f"🔍 Found token request: {url[:80]}...")
                                
                                # Get the response body
                                try:
                                    body = driver.execute_cdp_cmd(
                                        'Network.getResponseBody',
                                        {'requestId': request_id}
                                    )
                                    token_data = json.loads(body['body'])
                                    print("✅ Captured token response!")
                                except Exception as e:
                                    print(f"   (Could not get response body: {e})")
                                    
                    except (json.JSONDecodeError, KeyError):
                        continue
                        
            except Exception as e:
                # Performance log might not be available yet
                pass
            
            if token_data and 'access_token' in token_data and 'refresh_token' in token_data:
                break
                
            time.sleep(1)
        
        if token_data and 'access_token' in token_data:
            # Save token
            with open(AUTH_TOKEN_FILE, 'w') as f:
                json.dump(token_data, f, indent=4)
            
            print("\n" + "=" * 60)
            print("✅ SUCCESS! Token saved to .betonline_auth_token")
            print("=" * 60)
            print("\nTest with: poetry run gm auth betonline")
            
            input("\nPress Enter to close browser...")
            return True
        else:
            print("\n" + "=" * 60)
            print("❌ Could not auto-capture token")
            print("=" * 60)
            print("\nMANUAL CAPTURE:")
            print("1. Open DevTools (F12) → Network tab")
            print("2. Log out and log back in (or refresh if already logged in)")
            print("3. Filter for 'token'")
            print("4. Find request to: .../openid-connect/token")
            print("5. Click it → Response tab → Copy the JSON")
            print("6. Save to .betonline_auth_token")
            
            input("\nPress Enter when done (or to close browser)...")
            return False
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        
        print("\nBrowser staying open for manual capture...")
        print("Press Enter when done...")
        input()
        return False
        
    finally:
        try:
            driver.quit()
        except:
            pass


if __name__ == "__main__":
    fetch_betonline_auth()
