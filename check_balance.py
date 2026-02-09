#!/usr/bin/env python3
"""
Quick script to check BetOnline balance without full system initialization.
"""

import os
import sys

# Set dummy POD_USER_ID to avoid initialization error
os.environ['POD_USER_ID'] = 'dummy_user_id'

# Now import after setting env var
from src.book.betonline import core as bo

def main():
    """Check BetOnline balance."""
    print("Checking BetOnline balance...")
    
    try:
        balance = bo.get_balance()
        print(f"\nBetOnline Balance: ${balance:,.2f}")
        
        # Check auth status
        auth_file = ".betonline_auth_token"
        if os.path.exists(auth_file):
            file_size = os.path.getsize(auth_file)
            print(f"\nAuth token file exists ({file_size} bytes)")
            if file_size < 100:
                print("⚠️  Auth token file seems too small - may need refresh")
        else:
            print("\n❌ Auth token file not found!")
            
    except Exception as e:
        print(f"\n❌ Error checking balance: {e}")
        print("\nTry refreshing auth token:")
        print("1. Go to https://www.betonline.ag")
        print("2. Login to your account")
        print("3. Open browser dev tools (F12)")
        print("4. Go to Network tab")
        print("5. Look for 'token' API call")
        print("6. Copy the response and save to .betonline_auth_token")


if __name__ == "__main__":
    main()