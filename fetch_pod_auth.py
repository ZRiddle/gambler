#!/usr/bin/env python3
"""
POD (Pinnacle Odds Dropper) auth token fetcher using Selenium.
Opens browser, waits for login, captures required session tokens.
"""

import json
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

AUTH_TOKEN_FILE = ".pod_auth_token"
POD_TERMINAL_URL = "https://www.pinnacleoddsdropper.com/terminal"


def fetch_pod_auth():
    """Fetch POD auth tokens interactively."""
    print("=" * 60)
    print("POD AUTH TOKEN FETCHER")
    print("=" * 60)
    print("\nINSTRUCTIONS:")
    print("1. A Chrome window will open to POD Terminal")
    print("2. Please login with your credentials")
    print("3. Once logged in, the script will capture tokens automatically")
    print("4. If auto-capture fails, manual instructions will be provided")
    print("=" * 60)
    
    # Setup Chrome with performance logging enabled
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    # Enable performance logging to capture network requests
    options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    
    driver = webdriver.Chrome(options=options)
    
    try:
        # Go to POD Terminal
        driver.get(POD_TERMINAL_URL)
        print("\n⏳ Waiting for login... Please login now.")
        
        # Wait for login (look for terminal-specific elements or cookies)
        max_wait = 300  # 5 minute timeout
        start_time = time.time()
        logged_in = False
        
        while time.time() - start_time < max_wait:
            # Check for Clerk session cookies
            cookies = driver.get_cookies()
            cookie_dict = {c['name']: c['value'] for c in cookies}
            
            # Look for __client cookie (indicates logged in)
            if '__client' in cookie_dict and '__client_uat' in cookie_dict:
                logged_in = True
                print("\n✅ Login detected! Capturing tokens...")
                break
            
            # Also check if URL changed to terminal (not login page)
            current_url = driver.current_url
            if '/terminal' in current_url and '__client' in cookie_dict:
                logged_in = True
                break
                
            time.sleep(2)
        
        if not logged_in:
            print("\n❌ Login timeout. Please try again.")
            return False
        
        # Now we need to capture the sess_id from network requests
        # The sess_id comes from a tokens API call to Clerk
        print("\n⏳ Capturing session ID from network...")
        
        # Give time for API calls to complete
        time.sleep(3)
        
        # Get cookies again
        cookies = driver.get_cookies()
        cookie_dict = {c['name']: c['value'] for c in cookies}
        
        # Extract tokens
        token_data = {}
        
        # Get cookies we need
        if '__client_uat' in cookie_dict:
            token_data['__client_uat'] = cookie_dict['__client_uat']
            print(f"  ✅ __client_uat: {cookie_dict['__client_uat'][:20]}...")
        
        if '__client' in cookie_dict:
            token_data['__client'] = cookie_dict['__client']
            print(f"  ✅ __client: {cookie_dict['__client'][:50]}...")
        
        if '__session' in cookie_dict:
            token_data['__session'] = cookie_dict['__session']
            print(f"  ✅ __session: {cookie_dict['__session'][:50]}...")
        
        # Try to get sess_id from performance logs
        sess_id = None
        try:
            logs = driver.get_log('performance')
            for log in logs:
                try:
                    message = json.loads(log['message'])['message']
                    if message.get('method') == 'Network.requestWillBeSent':
                        url = message.get('params', {}).get('request', {}).get('url', '')
                        # Look for Clerk tokens URL which contains sess_id
                        if 'clerk' in url and 'sessions' in url and 'tokens' in url:
                            # Extract sess_id from URL like .../sessions/sess_xxx/tokens
                            match = re.search(r'/sessions/(sess_[^/]+)/tokens', url)
                            if match:
                                sess_id = match.group(1)
                                print(f"  ✅ sess_id: {sess_id}")
                                break
                except:
                    continue
        except Exception as e:
            print(f"  ⚠️ Could not capture sess_id from network: {e}")
        
        if sess_id:
            token_data['sess_id'] = sess_id
        
        # Check if we have all required tokens
        required = ['sess_id', '__client_uat', '__client']
        missing = [k for k in required if k not in token_data]
        
        if missing:
            print(f"\n⚠️ Missing tokens: {missing}")
            print("\n" + "=" * 60)
            print("MANUAL CAPTURE REQUIRED")
            print("=" * 60)
            print("\n1. In the browser, open Developer Tools (F12)")
            print("2. Go to Network tab")
            print("3. Filter by 'tokens' or look for Clerk API calls")
            print("4. Find a request to: clerk.pinnacleoddsdropper.com/.../sessions/.../tokens")
            print("\nFrom that request, get:")
            print("  - sess_id: from the URL (looks like sess_xxxx)")
            print("  - __client_uat: from Request Cookies")
            print("  - __client: from Request Cookies")
            print("  - __session: from Request Cookies (may appear after page load)")
            
            # Prompt for manual input
            print("\n" + "-" * 40)
            if 'sess_id' not in token_data:
                sess_id = input("Enter sess_id (starts with 'sess_'): ").strip()
                if sess_id:
                    token_data['sess_id'] = sess_id
            
            if '__client_uat' not in token_data:
                client_uat = input("Enter __client_uat: ").strip()
                if client_uat:
                    token_data['__client_uat'] = client_uat
            
            if '__client' not in token_data:
                client = input("Enter __client (long JWT token): ").strip()
                if client:
                    token_data['__client'] = client
        
        # __session will be refreshed by the system, but grab it if available
        if '__session' not in token_data:
            token_data['__session'] = ""  # Will be set by refresh_session()
        
        # Validate we have minimum required
        if all(k in token_data for k in ['sess_id', '__client_uat', '__client']):
            # Save token file
            with open(AUTH_TOKEN_FILE, 'w') as f:
                json.dump(token_data, f, indent=4)
            
            print("\n" + "=" * 60)
            print("✅ SUCCESS! Tokens saved to .pod_auth_token")
            print("=" * 60)
            print("\nNext steps:")
            print("1. Export your POD_USER_ID:")
            print("   export POD_USER_ID='user_xxxxx'")
            print("   (Find this in browser console or look for 'user_' in page source)")
            print("\n2. Test with:")
            print("   poetry run gm auth")
            print("=" * 60)
            
            # Try to find user_id
            try:
                page_source = driver.page_source
                user_match = re.search(r'user_[a-zA-Z0-9]+', page_source)
                if user_match:
                    user_id = user_match.group(0)
                    print(f"\n🔍 Found potential POD_USER_ID: {user_id}")
                    print(f"   Run: export POD_USER_ID='{user_id}'")
            except:
                pass
            
            return True
        else:
            print("\n❌ Could not capture all required tokens.")
            print("Please try the manual approach described above.")
            return False
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        input("\nPress Enter to close the browser...")
        driver.quit()


if __name__ == "__main__":
    fetch_pod_auth()
