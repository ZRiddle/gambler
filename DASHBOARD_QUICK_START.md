# Dashboard Quick Start Guide

## Build the MVP in 3 Days with Streamlit

This is a **step-by-step guide** to get a working dashboard running locally in under 3 hours.

---

## Prerequisites

```bash
# Check Python version (need 3.11+)
python --version

# Navigate to project
cd /path/to/gambler

# Activate poetry environment
poetry shell

# Install Streamlit and dependencies
poetry add streamlit plotly
```

---

## Step 1: Create Dashboard File (30 min)

Create `/sessions/sleepy-modest-archimedes/mnt/Repos/gambler/dashboard.py`:

```python
"""
Sports Betting Automation Dashboard
Main Streamlit application
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from sqlalchemy import func, case, text

# Add src to path
import sys
sys.path.insert(0, '/sessions/sleepy-modest-archimedes/mnt/Repos/gambler')

from src.db import get_session, Bet, Book, Event, Sport, Line
from src.report.stats import dollar_str, add_color

# Page config
st.set_page_config(
    page_title="Betting Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    [data-testid="metric-container"] {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 10px;
    }
    </style>
""", unsafe_allow_html=True)

# Title
st.title("📊 Sports Betting Automation Dashboard")
st.markdown("---")

# Initialize session
@st.cache_resource
def get_db_session():
    return get_session()

session = get_db_session()

# ============================================================================
# SIDEBAR: Date Range & Filters
# ============================================================================

with st.sidebar:
    st.header("⚙️ Controls")

    # Date range selector
    date_range = st.selectbox(
        "Select Time Period",
        options=["24 Hours", "7 Days", "30 Days", "All Time"],
        index=1
    )

    # Map to days
    days_map = {"24 Hours": 1, "7 Days": 7, "30 Days": 30, "All Time": 10000}
    days_back = days_map[date_range]
    cutoff_date = datetime.utcnow() - timedelta(days=days_back)

    # Sport filter
    sports = session.query(Sport.name).all()
    sport_names = [s[0] for s in sports] + ["All Sports"]
    selected_sport = st.selectbox("Filter by Sport", sport_names, index=len(sport_names)-1)

    # Book filter
    books = session.query(Book.name).all()
    book_names = [b[0] for b in books] + ["All Books"]
    selected_book = st.selectbox("Filter by Book", book_names, index=len(book_names)-1)

    st.markdown("---")
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

@st.cache_data(ttl=60)
def get_time_filtered_bets(days_back=7, sport_filter="All Sports", book_filter="All Books"):
    """Get bets filtered by time and other criteria."""
    cutoff_date = datetime.utcnow() - timedelta(days=days_back)

    query = session.query(Bet).filter(
        Bet.status == 'SUCCESS',
        Bet.is_winner.isnot(None),
        Bet.created_at > cutoff_date
    )

    if sport_filter != "All Sports":
        query = query.join(Event).join(Sport).filter(Sport.name == sport_filter)

    if book_filter != "All Books":
        query = query.filter(Bet.book_id == session.query(Book).filter(Book.name == book_filter).first().id)

    return query.all()

@st.cache_data(ttl=60)
def get_open_bets():
    """Get currently open bets."""
    return session.query(Bet).filter(
        Bet.status == 'SUCCESS',
        Bet.is_winner.is_(None)
    ).all()

@st.cache_data(ttl=60)
def get_daily_stats(days_back=30):
    """Get daily P&L stats."""
    cutoff_date = datetime.utcnow() - timedelta(days=days_back)

    df = pd.read_sql(text("""
        SELECT
            DATE(created_at) as date,
            COUNT(*) as bets,
            SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as wins,
            SUM(bet_amount) as risked,
            SUM(CASE WHEN is_winner THEN win_amount - bet_amount ELSE -bet_amount END) as profit
        FROM bet
        WHERE status = 'SUCCESS' AND is_winner IS NOT NULL
            AND created_at > :cutoff
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    """), session.bind, params={"cutoff": cutoff_date})

    return df.sort_values('date')

# ============================================================================
# ROW 1: KEY METRICS
# ============================================================================

st.markdown("## 📈 Key Metrics")

bets = get_time_filtered_bets(days_back, selected_sport, selected_book)

if bets:
    wins = sum(1 for b in bets if b.is_winner)
    loss = len(bets) - wins
    win_rate = wins / len(bets) if bets else 0

    total_risked = sum(b.bet_amount for b in bets)
    total_won = sum(b.win_amount for b in bets)
    profit = total_won - total_risked
    roi = profit / total_risked if total_risked > 0 else 0

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Bets",
        f"{len(bets)}",
        f"{wins}W {loss}L"
    )

    col2.metric(
        "Win Rate",
        f"{win_rate:.1%}",
        f"+{wins - (len(bets)//2)}" if wins > len(bets)//2 else f"-{(len(bets)//2) - wins}"
    )

    col3.metric(
        "Profit",
        f"${profit:,.2f}",
        f"{roi:.1%} ROI" if roi >= 0 else f"{roi:.1%} ROI",
        delta_color="inverse"
    )

    col4.metric(
        "Risked",
        f"${total_risked:,.2f}",
        f"Avg: ${total_risked/len(bets):,.0f}"
    )
else:
    st.info("No bets found for selected filters")

# ============================================================================
# ROW 2: OPEN BETS
# ============================================================================

st.markdown("## 🎯 Open Bets (Currently In Play)")

open_bets = get_open_bets()

if open_bets:
    open_data = []
    for b in open_bets:
        open_data.append({
            'Book': b.book.name if b.book else "Unknown",
            'Sport': b.event.sport.name if b.event and b.event.sport else "Unknown",
            'Event': b.event.name if b.event else "Unknown",
            'Market': b.line.market if b.line else "Unknown",
            'Side': b.line.name if b.line else "Unknown",
            'Odds': b.odds,
            'Bet': f"${b.bet_amount:.2f}",
            'To Win': f"${b.to_win:.2f}",
        })

    df_open = pd.DataFrame(open_data)
    st.dataframe(df_open, use_container_width=True, hide_index=True)

    # Summary
    open_total_risk = sum(b.bet_amount for b in open_bets)
    open_total_win = sum(b.to_win for b in open_bets)

    col1, col2 = st.columns(2)
    col1.metric("Total At Risk", f"${open_total_risk:,.2f}")
    col2.metric("Total To Win", f"${open_total_win:,.2f}")
else:
    st.info("✅ No open bets - all positions closed or graded!")

# ============================================================================
# ROW 3: BOOK BREAKDOWN
# ============================================================================

st.markdown("## 📚 Performance by Book")

book_data = []
for book in session.query(Book).all():
    book_bets = [b for b in bets if b.book_id == book.id]
    if not book_bets:
        continue

    book_wins = sum(1 for b in book_bets if b.is_winner)
    book_risked = sum(b.bet_amount for b in book_bets)
    book_profit = sum(b.win_amount - b.bet_amount if b.is_winner else -b.bet_amount for b in book_bets)

    book_data.append({
        'Book': book.name,
        'Bets': len(book_bets),
        'Wins': book_wins,
        'Win Rate': f"{book_wins/len(book_bets):.1%}",
        'Risked': f"${book_risked:,.2f}",
        'Profit': f"${book_profit:,.2f}",
        'ROI': f"{book_profit/book_risked:.1%}" if book_risked > 0 else "N/A"
    })

if book_data:
    df_books = pd.DataFrame(book_data)
    st.dataframe(df_books, use_container_width=True, hide_index=True)
else:
    st.info("No book data available for selected period")

# ============================================================================
# ROW 4: SPORT PERFORMANCE
# ============================================================================

st.markdown("## ⚽ Performance by Sport")

sport_data = []
for sport in session.query(Sport).all():
    sport_bets = [b for b in bets if b.event and b.event.sport_id == sport.id]
    if not sport_bets:
        continue

    sport_wins = sum(1 for b in sport_bets if b.is_winner)
    sport_risked = sum(b.bet_amount for b in sport_bets)
    sport_profit = sum(b.win_amount - b.bet_amount if b.is_winner else -b.bet_amount for b in sport_bets)

    sport_data.append({
        'Sport': sport.name,
        'Bets': len(sport_bets),
        'Wins': sport_wins,
        'Profit': sport_profit,
        'ROI': sport_profit / sport_risked if sport_risked > 0 else 0
    })

if sport_data:
    df_sports = pd.DataFrame(sport_data).sort_values('Profit', ascending=False)

    # Chart
    fig = px.bar(df_sports, x='Sport', y='Profit', color='Profit',
                 title='Profit by Sport',
                 color_continuous_scale=['red', 'yellow', 'green'],
                 labels={'Profit': 'Profit ($)'})
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

    # Table
    st.dataframe(
        df_sports[['Sport', 'Bets', 'Wins', 'Profit', 'ROI']].style.format({'ROI': '{:.1%}', 'Profit': '${:,.2f}'}),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No sport data available")

# ============================================================================
# ROW 5: DAILY P&L TREND
# ============================================================================

st.markdown("## 📉 Daily P&L Trend")

daily_stats = get_daily_stats(days_back)

if not daily_stats.empty:
    daily_stats['cumulative_profit'] = daily_stats['profit'].sort_values(ignore_index=True).cumsum()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=daily_stats['date'],
        y=daily_stats['cumulative_profit'],
        mode='lines+markers',
        name='Cumulative Profit',
        line=dict(color='#1f77b4', width=3),
        fill='tozeroy'
    ))
    fig.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="Break Even")
    fig.update_layout(
        title='Cumulative P&L Over Time',
        xaxis_title='Date',
        yaxis_title='Cumulative Profit ($)',
        height=400,
        hovermode='x unified'
    )
    st.plotly_chart(fig, use_container_width=True)

    # Daily table
    st.dataframe(
        daily_stats[['date', 'bets', 'wins', 'risked', 'profit']].style.format({
            'risked': '${:,.2f}',
            'profit': '${:,.2f}'
        }),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No daily data available")

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
col1, col2, col3 = st.columns(3)
with col1:
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.caption(f"Data from: bet.db ({days_back} days)")
with col3:
    st.caption("EVFrontRunner Dashboard v0.1")
```

---

## Step 2: Run the Dashboard (5 min)

```bash
# From project root
streamlit run dashboard.py

# Opens automatically at http://localhost:8501
```

**Expected output:**
```
  You can now view your Streamlit app in your browser.
  Local URL: http://localhost:8501
  Network URL: http://192.168.x.x:8501
```

Open http://localhost:8501 in your browser. Done! ✅

---

## Step 3: Customize & Extend (Optional)

### Add More Metrics

```python
# Add to metrics section
avg_odds = sum(b.odds for b in bets) / len(bets) if bets else 0
st.metric("Avg Odds", f"{avg_odds:,.0f}")
```

### Add Dark Mode

```python
# Add to beginning
import streamlit as st
st.set_page_config(
    ...
    theme="dark"  # or "light"
)
```

### Add Multi-Sport Comparison

```python
# Add pie chart
fig = px.pie(df_sports, values='Bets', names='Sport, title='Bet Distribution')
st.plotly_chart(fig, use_container_width=True)
```

---

## Step 4: Deploy (Optional)

### Deploy to Streamlit Cloud (FREE)

1. Push code to GitHub
   ```bash
   git add dashboard.py
   git commit -m "Add betting dashboard"
   git push origin main
   ```

2. Go to https://share.streamlit.io
3. Click "New app"
4. Select your GitHub repo, branch, and file
5. Click "Deploy"
6. Get public URL (e.g., https://myname-gambler-dashboard.streamlit.app)

### Deploy via Docker

```dockerfile
# Dockerfile
FROM python:3.11
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8501
CMD ["streamlit", "run", "dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t betting-dashboard .
docker run -p 8501:8501 betting-dashboard
```

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'src'"

Add this to top of `dashboard.py`:
```python
import sys
sys.path.insert(0, '/path/to/gambler')
```

### "SQLAlchemy Error: database is locked"

Multiple connections conflict. Use:
```python
@st.cache_resource
def get_db_session():
    return get_session()

session = get_db_session()  # Use same connection throughout
```

### Slow dashboard on first load

Add caching:
```python
@st.cache_data(ttl=60)  # Cache for 60 seconds
def expensive_query():
    # ...
    return result
```

### Dashboard won't connect to database

Check bet.db path:
```python
# Verify it exists
import os
print(os.path.exists('bet.db'))  # Should be True
```

---

## What's Next?

After you have the MVP running:

1. **Add Shadow Betting View:**
   ```python
   # Add to dashboard after row 5
   st.markdown("## 🧪 Shadow Betting Lab")
   # Compare real vs. hypothetical strategies
   ```

2. **Add Line Shopping View:**
   ```python
   # Show best line usage and edge captured
   ```

3. **Add CLV Tracking:**
   ```python
   # Track closing line value over time
   ```

4. **Optimize for Production:**
   - Add PostgreSQL instead of SQLite
   - Implement caching layer
   - Add user authentication

---

## Complete Streamlit Documentation

- [Streamlit Docs](https://docs.streamlit.io)
- [Plotly Dash Examples](https://plotly.com/python/)
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/)

Good luck! 🚀
