
import streamlit as st
import pandas as pd
import sqlite3
from datetime import date
from dateutil.relativedelta import relativedelta

DB_PATH = "data.db"
CURRENCY = "LKR"

# --------- DB helpers ---------
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS properties(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT,
            rent_amount REAL DEFAULT 0,
            rent_frequency TEXT DEFAULT 'Monthly'
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tenants(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS leases(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            property_id INTEGER NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT,
            rent_amount REAL NOT NULL,
            deposit REAL DEFAULT 0,
            active INTEGER DEFAULT 1,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
            FOREIGN KEY (property_id) REFERENCES properties(id) ON DELETE CASCADE
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lease_id INTEGER NOT NULL,
            paid_on TEXT NOT NULL,
            amount REAL NOT NULL,
            method TEXT,
            notes TEXT,
            period TEXT,
            FOREIGN KEY (lease_id) REFERENCES leases(id) ON DELETE CASCADE
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS maintenance(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            property_id INTEGER NOT NULL,
            reported_on TEXT NOT NULL,
            description TEXT,
            cost REAL DEFAULT 0,
            status TEXT DEFAULT 'Open',
            FOREIGN KEY (property_id) REFERENCES properties(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    return conn

def df(query, params=()):
    conn = get_conn()
    return pd.read_sql_query(query, conn, params=params)

def exec_sql(sql, params=()):
    conn = get_conn()
    conn.execute(sql, params)
    conn.commit()

def monthly_period(dt_):
    return f"{dt_.year:04d}-{dt_.month:02d}"

# --------- UI ---------
st.set_page_config(page_title="Rental Manager (Sri Lanka)", layout="wide")
st.title("🏠 Rental Manager (Sri Lanka)")
st.caption("Free, self-hosted Streamlit app. Currency: LKR.")

init_db()

# Optional simple auth via secrets
required_password = st.secrets.get("ADMIN_PASSWORD", None)
if required_password:
    pwd = st.text_input("Admin password", type="password")
    if pwd != required_password:
        st.stop()

tab_dash, tab_props, tab_tenants, tab_leases, tab_pay, tab_maint, tab_reports = st.tabs(
    ["📊 Dashboard", "🏢 Properties", "👤 Tenants", "📃 Leases", "💸 Payments", "🛠️ Maintenance", "📑 Reports / Export"]
)

with tab_props:
    st.subheader("Properties")
    with st.form("add_property"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Name *")
        address = c2.text_input("Address")
        c3, c4 = st.columns(2)
        rent_amount = c3.number_input(f"Standard Rent Amount ({CURRENCY})", min_value=0.0, step=100.0)
        rent_freq = c4.selectbox("Rent Frequency", ["Monthly", "Weekly"])
        if st.form_submit_button("Add Property") and name:
            exec_sql("INSERT INTO properties(name,address,rent_amount,rent_frequency) VALUES(?,?,?,?)",
                     (name, address, rent_amount, rent_freq))
            st.success("Property added.")
    st.dataframe(df("SELECT * FROM properties"))

with tab_tenants:
    st.subheader("Tenants")
    with st.form("add_tenant"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Full Name *")
        phone = c2.text_input("Phone")
        email = c1.text_input("Email")
        if st.form_submit_button("Add Tenant") and name:
            exec_sql("INSERT INTO tenants(name,phone,email) VALUES(?,?,?)",
                     (name, phone, email))
            st.success("Tenant added.")
    st.dataframe(df("SELECT * FROM tenants"))

with tab_leases:
    st.subheader("Leases")
    props = df("SELECT id, name FROM properties")
    tenants = df("SELECT id, name FROM tenants")
    with st.form("add_lease"):
        c1, c2 = st.columns(2)
        tenant_name = c1.selectbox("Tenant *", tenants["name"].tolist()) if not tenants.empty else None
        property_name = c2.selectbox("Property *", props["name"].tolist()) if not props.empty else None
        c3, c4 = st.columns(2)
        start = c3.date_input("Start Date", value=date.today())
        end = c4.date_input("End Date (optional)", value=None)
        c5, c6 = st.columns(2)
        rent = c5.number_input(f"Rent ({CURRENCY}) *", min_value=0.0, step=100.0)
        deposit = c6.number_input(f"Deposit ({CURRENCY})", min_value=0.0, step=100.0)
        active = st.checkbox("Active", value=True)
        submit = st.form_submit_button("Create Lease")
        if submit:
            if tenants.empty or props.empty:
                st.error("Add at least one Tenant and one Property first.")
            else:
                tid = int(tenants.loc[tenants["name"]==tenant_name, "id"].values[0])
                pid = int(props.loc[props["name"]==property_name, "id"].values[0])
                end_txt = end.isoformat() if hasattr(end, "isoformat") else None
                exec_sql(
                    "INSERT INTO leases(tenant_id,property_id,start_date,end_date,rent_amount,deposit,active) VALUES(?,?,?,?,?,?,?)",
                    (tid, pid, start.isoformat(), end_txt, rent, deposit, 1 if active else 0)
                )
                st.success("Lease created.")
    st.dataframe(df("""
        SELECT l.id, t.name as tenant, p.name as property, l.start_date, l.end_date, 
               l.rent_amount, l.deposit, l.active
        FROM leases l
        JOIN tenants t ON t.id = l.tenant_id
        JOIN properties p ON p.id = l.property_id
    """))

with tab_pay:
    st.subheader("Payments")
    leases = df("""
        SELECT l.id, t.name || ' - ' || p.name AS lease_name, l.rent_amount
        FROM leases l
        JOIN tenants t ON t.id = l.tenant_id
        JOIN properties p ON p.id = l.property_id
        WHERE l.active = 1
    """)
    with st.form("add_payment"):
        if leases.empty:
            st.info("No active leases. Create a lease first.")
        else:
            lease_display = leases["lease_name"].tolist()
            lease_choice = st.selectbox("Lease", lease_display)
            lease_id = int(leases.loc[leases["lease_name"]==lease_choice, "id"].values[0])
            paid_on = st.date_input("Paid on", value=date.today())
            amount = st.number_input(f"Amount ({CURRENCY})", min_value=0.0, step=100.0)
            method = st.selectbox("Method", ["Cash","Bank Transfer","Card","Online"])
            period = st.text_input("Period (YYYY-MM)", value=monthly_period(date.today()))
            notes = st.text_area("Notes", value="")
            if st.form_submit_button("Record Payment"):
                exec_sql(
                    "INSERT INTO payments(lease_id,paid_on,amount,method,notes,period) VALUES(?,?,?,?,?,?)",
                    (lease_id, paid_on.isoformat(), amount, method, notes, period)
                )
                st.success("Payment recorded.")
    st.dataframe(df("""
        SELECT p.id, p.period, t.name AS tenant, pr.name AS property, p.amount, p.method, p.paid_on
        FROM payments p
        JOIN leases l ON l.id = p.lease_id
        JOIN tenants t ON t.id = l.tenant_id
        JOIN properties pr ON pr.id = l.property_id
        ORDER BY p.paid_on DESC
    """))

with tab_maint:
    st.subheader("Maintenance")
    props = df("SELECT id, name FROM properties")
    with st.form("add_maint"):
        if props.empty:
            st.info("Add a property first.")
        else:
            prop_choice = st.selectbox("Property", props["name"].tolist())
            pid = int(props.loc[props["name"]==prop_choice, "id"].values[0])
            reported_on = st.date_input("Reported on", value=date.today())
            desc = st.text_area("Description")
            cost = st.number_input(f"Cost ({CURRENCY})", min_value=0.0, step=100.0)
            status = st.selectbox("Status", ["Open","In Progress","Closed"])
            if st.form_submit_button("Add Ticket"):
                exec_sql(
                    "INSERT INTO maintenance(property_id,reported_on,description,cost,status) VALUES(?,?,?,?,?)",
                    (pid, reported_on.isoformat(), desc, cost, status)
                )
                st.success("Maintenance ticket added.")
    st.dataframe(df("""
        SELECT m.id, pr.name AS property, m.reported_on, m.description, m.cost, m.status
        FROM maintenance m
        JOIN properties pr ON pr.id = m.property_id
        ORDER BY m.reported_on DESC
    """))

with tab_reports:
    st.subheader("Reports / Export")
    today = date.today()
    this_period = monthly_period(today)
    income_df = df("SELECT IFNULL(SUM(amount),0) AS income FROM payments WHERE period = ?", (this_period,))
    income = float(income_df.iloc[0]["income"]) if not income_df.empty else 0.0

    leases_all = df("SELECT id, rent_amount, start_date, COALESCE(end_date,'') as end_date, active FROM leases")
    expected = leases_all[leases_all["active"]==1]["rent_amount"].sum() if not leases_all.empty else 0.0
    st.metric(f"Income for {this_period}", f"{CURRENCY} {income:,.0f}")
    st.metric("Expected monthly rent (active leases)", f"{CURRENCY} {expected:,.0f}")

    st.markdown("### Export tables")
    tbl = st.selectbox("Choose table", ["properties","tenants","leases","payments","maintenance"])
    if st.button("Prepare CSV"):
        out = df(f"SELECT * FROM {tbl}")
        st.download_button("Download CSV", data=out.to_csv(index=False).encode("utf-8"),
                           file_name=f"{tbl}.csv", mime="text/csv")

with tab_dash:
    st.subheader("Dashboard")
    props_count = int(df("SELECT COUNT(*) AS c FROM properties").iloc[0]["c"])
    active_leases = int(df("SELECT COUNT(*) AS c FROM leases WHERE active=1").iloc[0]["c"])
    occ = (active_leases/props_count*100.0) if props_count else 0.0

    today = date.today()
    this_period = monthly_period(today)
    income_df = df("SELECT IFNULL(SUM(amount),0) AS income FROM payments WHERE period = ?", (this_period,))
    income = float(income_df.iloc[0]["income"]) if not income_df.empty else 0.0

    leases_active = df("SELECT id, rent_amount FROM leases WHERE active=1")
    expected = leases_active["rent_amount"].sum() if not leases_active.empty else 0.0
    dues = max(expected - income, 0.0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Occupancy", f"{occ:.0f}%")
    c2.metric(f"This month income ({this_period})", f"{CURRENCY} {income:,.0f}")
    c3.metric("Outstanding (dues)", f"{CURRENCY} {dues:,.0f}")

    st.markdown("#### Recent payments")
    st.dataframe(df("""
        SELECT p.period, t.name AS tenant, pr.name AS property, p.amount, p.method, p.paid_on
        FROM payments p
        JOIN leases l ON l.id = p.lease_id
        JOIN tenants t ON t.id = l.tenant_id
        JOIN properties pr ON pr.id = l.property_id
        ORDER BY p.paid_on DESC LIMIT 10
    """))
