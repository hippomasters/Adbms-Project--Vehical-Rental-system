import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from db import run_query, is_connected

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="VehicleRent Pro",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=DM+Sans:wght@300;400;500&display=swap');

:root {
    --primary:   #FF5733;
    --primary-d: #C0392B;
    --dark:      #0D0D0D;
    --card:      #161616;
    --border:    #2A2A2A;
    --muted:     #888;
    --text:      #F0EDE8;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif !important;
    background: #0D0D0D !important;
    color: #F0EDE8 !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: #111111 !important;
    border-right: 1px solid #2A2A2A !important;
}
[data-testid="stSidebar"] * { color: #F0EDE8 !important; }
[data-testid="stSidebarNav"] a { border-radius: 8px !important; }
[data-testid="stSidebarNav"] a:hover { background: #1E1E1E !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background: #FF5733 !important; color: white !important;
}

/* Main header */
h1, h2, h3 { font-family: 'Syne', sans-serif !important; letter-spacing: -0.5px; }
h1 { font-weight: 800 !important; font-size: 2.4rem !important; }
h2 { font-weight: 700 !important; }
h3 { font-weight: 600 !important; }

/* Metric cards */
[data-testid="metric-container"] {
    background: #161616 !important;
    border: 1px solid #2A2A2A !important;
    border-radius: 14px !important;
    padding: 16px 20px !important;
}
[data-testid="stMetricValue"] {
    font-family: 'Syne', sans-serif !important;
    font-size: 2rem !important;
    font-weight: 800 !important;
    color: #FF5733 !important;
}
[data-testid="stMetricLabel"] { color: #888 !important; font-size: 0.8rem !important; }
[data-testid="stMetricDelta"] { font-size: 0.75rem !important; }

/* Buttons */
.stButton > button {
    background: #FF5733 !important;
    color: white !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: 0.3px !important;
    transition: all 0.2s !important;
}
.stButton > button:hover { background: #C0392B !important; transform: translateY(-1px); }

/* Inputs */
.stTextInput > div > div > input,
.stSelectbox > div > div,
.stNumberInput > div > div > input,
.stDateInput > div > div > input {
    background: #1A1A1A !important;
    border: 1px solid #2A2A2A !important;
    color: #F0EDE8 !important;
    border-radius: 8px !important;
}
.stTextInput > div > div > input:focus,
.stSelectbox > div > div:focus {
    border-color: #FF5733 !important;
    box-shadow: 0 0 0 2px rgba(255,87,51,0.15) !important;
}

/* Dataframes */
[data-testid="stDataFrame"] { border-radius: 12px !important; overflow: hidden !important; }
.dataframe { background: #161616 !important; }

/* Success / Error / Warning */
.stSuccess { background: #0D2B1A !important; border: 1px solid #1A5C34 !important; border-radius: 10px !important; }
.stError   { background: #2B0D0D !important; border: 1px solid #5C1A1A !important; border-radius: 10px !important; }
.stWarning { background: #2B200D !important; border: 1px solid #5C3D1A !important; border-radius: 10px !important; }

/* Expander */
.streamlit-expanderHeader {
    background: #161616 !important;
    border: 1px solid #2A2A2A !important;
    border-radius: 10px !important;
    font-family: 'Syne', sans-serif !important;
}

/* Tabs */
.stTabs [role="tablist"] { border-bottom: 1px solid #2A2A2A !important; }
.stTabs [role="tab"] { font-family: 'Syne', sans-serif !important; font-weight: 600 !important; color: #888 !important; }
.stTabs [aria-selected="true"] { color: #FF5733 !important; border-bottom: 2px solid #FF5733 !important; }

/* Divider */
hr { border-color: #2A2A2A !important; }

/* Info boxes */
.info-card {
    background: #161616;
    border: 1px solid #2A2A2A;
    border-radius: 14px;
    padding: 20px 24px;
    margin-bottom: 12px;
}
.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
    font-family: 'Syne', sans-serif;
}
.badge-green  { background: #0D2B1A; color: #4CAF7D; border: 1px solid #1A5C34; }
.badge-orange { background: #2B1800; color: #FF9849; border: 1px solid #5C3010; }
.badge-red    { background: #2B0D0D; color: #FF6B6B; border: 1px solid #5C1A1A; }
.badge-blue   { background: #0D1A2B; color: #5BC4FF; border: 1px solid #1A3B5C; }
.badge-gray   { background: #1A1A1A; color: #888;    border: 1px solid #2A2A2A; }

/* Plotly charts background */
.js-plotly-plot { border-radius: 12px !important; }

/* Page title accent line */
.title-accent {
    width: 50px; height: 4px;
    background: #FF5733;
    border-radius: 2px;
    margin-bottom: 24px;
}

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #111; }
::-webkit-scrollbar-thumb { background: #333; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #FF5733; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar branding ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style='padding:16px 0 8px'>
      <div style='font-family:Syne,sans-serif;font-size:22px;font-weight:800;color:#FF5733;letter-spacing:-0.5px'>
        🚗 VehicleRent
      </div>
      <div style='font-size:11px;color:#555;font-weight:500;letter-spacing:1.5px;text-transform:uppercase;margin-top:2px'>
        Fleet Management Pro
      </div>
    </div>
    <hr style='margin:8px 0 16px'>
    """, unsafe_allow_html=True)

    connected = is_connected()
    if connected:
        st.markdown('<span class="badge badge-green">● DB Connected</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="badge badge-red">● DB Offline</span>', unsafe_allow_html=True)
        st.caption("Edit `db.py` to set your credentials.")

    st.markdown("<br>", unsafe_allow_html=True)

# ── DASHBOARD ────────────────────────────────────────────────────────────────
st.markdown("# Dashboard")
st.markdown('<div class="title-accent"></div>', unsafe_allow_html=True)

if not is_connected():
    st.error("⚠️ Cannot connect to the database. Please update your credentials in `db.py` and restart.")
    st.info("""
    **Quick fix:**
    1. Open `db.py` in any text editor
    2. Change `user`, `password`, `dbname` to match your PostgreSQL setup
    3. Re-run `streamlit run app.py`
    """)
    st.stop()

# ── KPI row ──────────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)

total_vehicles = run_query("SELECT COUNT(*) as n FROM vehicle")
available      = run_query("SELECT COUNT(*) as n FROM vehicle WHERE status='available'")
active_bookings= run_query("SELECT COUNT(*) as n FROM booking WHERE status='confirmed'")
total_revenue  = run_query("SELECT COALESCE(SUM(amount),0) as n FROM payment")
open_damage    = run_query("SELECT COUNT(*) as n FROM damage_report WHERE status IN ('reported','under_review')")

with k1:
    n = int(total_vehicles["n"].iloc[0]) if not total_vehicles.empty else 0
    st.metric("Total Fleet", n)
with k2:
    n = int(available["n"].iloc[0]) if not available.empty else 0
    st.metric("Available Now", n)
with k3:
    n = int(active_bookings["n"].iloc[0]) if not active_bookings.empty else 0
    st.metric("Active Bookings", n)
with k4:
    n = float(total_revenue["n"].iloc[0]) if not total_revenue.empty else 0
    st.metric("Total Revenue", f"₹{n:,.0f}")
with k5:
    n = int(open_damage["n"].iloc[0]) if not open_damage.empty else 0
    st.metric("Open Damage Reports", n, delta=f"-{n} to resolve" if n else None, delta_color="inverse")

st.markdown("<br>", unsafe_allow_html=True)

# ── Charts row ───────────────────────────────────────────────────────────────
col1, col2 = st.columns([1.2, 1])

with col1:
    st.markdown("### Revenue by Branch")
    rev = run_query("SELECT branch_name, COALESCE(total_revenue,0) as revenue FROM vw_revenue_by_branch")
    if not rev.empty:
        fig = px.bar(
            rev, x="branch_name", y="revenue",
            color="revenue",
            color_continuous_scale=["#2A2A2A", "#FF5733"],
            labels={"branch_name": "", "revenue": "Revenue (₹)"},
            template="plotly_dark",
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
            coloraxis_showscale=False,
            font_family="DM Sans",
            margin=dict(l=0, r=0, t=10, b=0),
            height=280,
        )
        fig.update_traces(marker_line_width=0, hovertemplate="₹%{y:,.0f}")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No revenue data yet.")

with col2:
    st.markdown("### Fleet Status")
    fleet = run_query("SELECT status, COUNT(*) as count FROM vehicle GROUP BY status")
    if not fleet.empty:
        colors = {"available":"#4CAF7D", "rented":"#FF9849", "maintenance":"#FF6B6B", "retired":"#555"}
        fig2 = px.pie(
            fleet, names="status", values="count",
            color="status",
            color_discrete_map=colors,
            hole=0.62,
            template="plotly_dark",
        )
        fig2.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_family="DM Sans",
            showlegend=True,
            legend=dict(orientation="v", x=1, y=0.5),
            margin=dict(l=0, r=0, t=10, b=0),
            height=280,
        )
        fig2.update_traces(textinfo="percent+label", hovertemplate="%{label}: %{value}")
        st.plotly_chart(fig2, use_container_width=True)

# ── Second row ───────────────────────────────────────────────────────────────
col3, col4 = st.columns(2)

with col3:
    st.markdown("### Fleet by Branch & Type")
    fs = run_query("SELECT * FROM vw_fleet_summary")
    if not fs.empty:
        fig3 = px.bar(
            fs, x="branch_name", y=["available","rented","in_maintenance"],
            barmode="stack",
            color_discrete_map={"available":"#4CAF7D","rented":"#FF9849","in_maintenance":"#FF6B6B"},
            labels={"branch_name":"","value":"Vehicles","variable":"Status"},
            template="plotly_dark",
        )
        fig3.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_family="DM Sans",
            legend_title="",
            margin=dict(l=0,r=0,t=10,b=0),
            height=260,
        )
        st.plotly_chart(fig3, use_container_width=True)

with col4:
    st.markdown("### Customer Loyalty Breakdown")
    loy = run_query("SELECT loyalty_level, COUNT(*) as count FROM customer GROUP BY loyalty_level")
    if not loy.empty:
        lcolors = {"bronze":"#CD7F32","silver":"#A8A9AD","gold":"#FFD700","platinum":"#A0D8EF"}
        fig4 = px.bar(
            loy, x="loyalty_level", y="count",
            color="loyalty_level",
            color_discrete_map=lcolors,
            template="plotly_dark",
            labels={"loyalty_level":"","count":"Customers"},
        )
        fig4.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_family="DM Sans",
            showlegend=False,
            margin=dict(l=0,r=0,t=10,b=0),
            height=260,
        )
        st.plotly_chart(fig4, use_container_width=True)

# ── Recent activity ──────────────────────────────────────────────────────────
st.markdown("### Recent Bookings")
recent = run_query("""
    SELECT b.booking_no,
           u.first_name || ' ' || u.last_name AS customer,
           b.start_date, b.end_date, b.status,
           v.make || ' ' || v.model AS vehicle
    FROM booking b
    JOIN customer c ON c.user_id = b.customer_id
    JOIN users    u ON u.user_id = c.user_id
    LEFT JOIN rental_agreement ra ON ra.booking_no = b.booking_no
    LEFT JOIN vehicle v ON v.vin = ra.vin
    ORDER BY b.booking_no DESC LIMIT 10
""")
if not recent.empty:
    st.dataframe(
        recent,
        use_container_width=True,
        hide_index=True,
        column_config={
            "booking_no": st.column_config.NumberColumn("Booking #", width="small"),
            "customer":   st.column_config.TextColumn("Customer"),
            "start_date": st.column_config.DateColumn("Start"),
            "end_date":   st.column_config.DateColumn("End"),
            "status":     st.column_config.TextColumn("Status"),
            "vehicle":    st.column_config.TextColumn("Vehicle"),
        }
    )
