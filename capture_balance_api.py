#!/usr/bin/env python3
"""
Capture the correct balance API endpoint from BetOnline.

Run this, then open BetOnline in Chrome, login, and check your balance.
The script will capture network requests to find the balance endpoint.
"""

import json
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

def capture_api_calls():
    """Open browser and capture API calls."""
    print("=" * 60)
    print("BETONLINE API ENDPOINT CAPTURE")
    print("=" * 60)
    print("\nINSTRUCTIONS:")
    print("1. A Chrome window will open")
    print("2. Login to BetOnline (sports.betonline.ag)")
    print("3. Navigate to see your balance or account page")
    print("4. The script will capture API calls and find balance endpoint")
    print("=" * 60)
    
    # Setup Chrome with performance logging
    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    
    driver = webdriver.Chrome(options=options)
    
    balance_endpoints = set()
    customer_endpoints = set()
    all_api_calls = set()
    
    try:
        driver.get("https://sports.betonline.ag")
        print("\n⏳ Monitoring API calls... Login and check your balance.\n")
        print("Looking for endpoints containing: balance, customer, account, wallet")
        print("-" * 60)
        
        start_time = time.time()
        max_wait = 300  # 5 minutes
        
        while time.time() - start_time < max_wait:
            try:
                logs = driver.get_log('performance')
                
                for log in logs:
                    try:
                        message = json.loads(log['message'])['message']
                        method = message.get('method', '')
                        
                        if method == 'Network.requestWillBeSent':
                            url = message.get('params', {}).get('request', {}).get('url', '')
                            
                            # Skip static assets
                            if any(ext in url for ext in ['.js', '.css', '.png', '.jpg', '.svg', '.woff', '.ico']):
                                continue
                            
                            # Track interesting API calls
                            if 'api' in url.lower():
                                all_api_calls.add(url[:150])
                                
                            # Look specifically for balance/account related endpoints
                            keywords = ['balance', 'customer', 'account', 'wallet', 'funds', 'profile']
                            for keyword in keywords:
                                if keyword in url.lower():
                                    if keyword == 'balance':
                                        balance_endpoints.add(url)
                                        print(f"🎯 BALANCE: {url}")
                                    elif keyword == 'customer':
                                        customer_endpoints.add(url)
                                        print(f"👤 CUSTOMER: {url}")
                                    else:
                                        print(f"📝 {keyword.upper()}: {url}")
                                        
                    except (json.JSONDecodeError, KeyError):
                        continue
                        
            except Exception:
                pass
            
            time.sleep(0.5)
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Stopped by user")
        
    finally:
        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        
        if balance_endpoints:
            print("\n🎯 BALANCE ENDPOINTS FOUND:")
            for url in balance_endpoints:
                print(f"   {url}")
                
        if customer_endpoints:
            print("\n👤 CUSTOMER ENDPOINTS FOUND:")
            for url in customer_endpoints:
                print(f"   {url}")
                
        print(f"\n📊 Total API calls captured: {len(all_api_calls)}")
        
        # Save all API calls for review
        with open('captured_api_calls.txt', 'w') as f:
            f.write("BALANCE ENDPOINTS:\n")
            for url in balance_endpoints:
                f.write(f"  {url}\n")
            f.write("\nCUSTOMER ENDPOINTS:\n")
            for url in customer_endpoints:
                f.write(f"  {url}\n")
            f.write("\nALL API CALLS:\n")
            for url in sorted(all_api_calls):
                f.write(f"  {url}\n")
        
        print("\n📁 Full list saved to: captured_api_calls.txt")
        
        try:
            input("\nPress Enter to close browser...")
            driver.quit()
        except:
            pass


if __name__ == "__main__":
    capture_api_calls()
