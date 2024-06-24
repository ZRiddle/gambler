from src.book.bovada.core import *
import src.book.bovada.scrape
import src.book.bovada.txn_history

requests.packages.urllib3.util.ssl_.DEFAULT_CIPHERS += 'AES256-GCM-SHA384'
