from src.book.busr.core import *
import src.book.busr.scrape
import src.book.busr.txn_history

requests.packages.urllib3.util.ssl_.DEFAULT_CIPHERS += 'AES256-GCM-SHA384'
