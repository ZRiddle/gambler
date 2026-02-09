#!/bin/bash
# Quick script to check balance with proper env setup

# Set dummy POD_USER_ID to avoid initialization errors
export POD_USER_ID="user_placeholder"

# Run Python with the check_balance script
cd /Users/sterlingblood/Repos/gambler
python3 -c "
import os
os.environ['POD_USER_ID'] = 'dummy'

try:
    from src.book.betonline import core as bo
    balance = bo.get_balance()
    print(f'BetOnline Balance: \${balance:,.2f}')
except Exception as e:
    print(f'Error: {e}')
    print('\\nYour auth token is expired. Please update it.')
"