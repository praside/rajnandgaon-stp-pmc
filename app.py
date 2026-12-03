import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib.parse
import hashlib
import secrets

st.set_page_config(page_title="Rajnandgaon STP - PMC Control Room", layout="wide", page_icon="🏗️")

# Indian Standard Time (IST) Helper
def now_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata"))

# Server-side active session registry (persists across reruns & refreshes of the same container)
@st.cache_resource
def get_session_store():
    return {
        "salt": secrets.token_hex(16),
        "sessions": {}  # token -> {"uid": exact_uid, "role": role, "pwd_hash": hash}
    }

SESSION_STORE = get_session_store()

def _pwd_digest(pwd):
    return hashlib.sha256(f"{str(pwd).strip()}::{SESSION_STORE['salt']}".encode()).hexdigest()

def create_server_session(uid, pwd, role):
    token = secrets.token_urlsafe(24)
    SESSION_STORE["sessions"][token] = {
        "uid": str(uid).strip(),
        "role": str(role).strip(),
        "pwd_hash": _pwd_digest(pwd)
    }
    return token

def validate_server_session(token, df_u):
    if not token:
        return None
    rec = SESSION_STORE["sessions"].get(token)
    if not rec or df_u is None or df_u.empty:
        return None
    matched = df_u[df_u["ID"].astype(str).str.strip().str.lower() == rec["uid"].lower()]
    if matched.empty:
        return None
    current_pwd = str(matched.iloc[0]["Password"]).strip()
    if _pwd_digest(current_pwd) != rec["pwd_hash"]:
        return None
    exact_uid = str(matched.iloc[0]["ID"]).strip()
    return exact_uid, resolve_user_role(exact_uid, matched.iloc[0]["Role"])

def revoke_server_session(token):
    if token and token in SESSION_STORE["sessions"]:
        SESSION_STORE["sessions"].pop(token, None)

# Modern Command-Center SaaS Styling (Light & Dark Mode Ready)
st.markdown("""
<style>
    :root {
        --bg-page: #f3f6fb;
        --bg-card: #ffffff;
        --bg-subtle: #f8fafc;
        --bg-overdue: #fff5f6;
        --bg-noaction: #fff9eb;
        --border-card: #e2e8f0;
        --text-main: #0f172a;
        --text-sub: #334155;
        --text-muted: #64748b;
        --accent: #2563eb;
        --accent-soft: #eff6ff;
        --code-bg: #f1f5f9;
        --shadow-card: 0 4px 14px rgba(15, 23, 42, 0.05);
    }

    @media (prefers-color-scheme: dark) {
        :root {
            --bg-page: #0b0f19;
            --bg-card: #131b2e;
            --bg-subtle: #1a243b;
            --bg-overdue: #261218;
            --bg-noaction: #261d0d;
            --border-card: #243049;
            --text-main: #f8fafc;
            --text-sub: #cbd5e1;
            --text-muted: #94a3b8;
            --accent: #60a5fa;
            --accent-soft: rgba(96, 165, 250, 0.14);
            --code-bg: #0f172a;
            --shadow-card: 0 6px 20px rgba(0, 0, 0, 0.45);
        }
    }

    [data-testid="stAppViewContainer"][data-theme="dark"],
    .stApp[data-theme="dark"] {
        --bg-page: #0b0f19;
        --bg-card: #131b2e;
        --bg-subtle: #1a243b;
        --bg-overdue: #261218;
        --bg-noaction: #261d0d;
        --border-card: #243049;
        --text-main: #f8fafc;
        --text-sub: #cbd5e1;
        --text-muted: #94a3b8;
        --accent: #60a5fa;
        --accent-soft: rgba(96, 165, 250, 0.14);
        --code-bg: #0f172a;
        --shadow-card: 0 6px 20px rgba(0, 0, 0, 0.45);
    }

    .stApp {
        background-color: var(--bg-page);
        color: var(--text-main);
    }

    .top-header-box {
        background: var(--bg-card);
        border: 1px solid var(--border-card);
        border-radius: 14px;
        padding: 14px 20px;
        box-shadow: var(--shadow-card);
        border-left: 5px solid var(--accent);
    }
    .top-header-title {
        margin: 0;
        font-size: 22px;
        font-weight: 800;
        color: var(--text-main) !important;
        letter-spacing: -0.2px;
    }
    .top-header-sub {
        margin: 4px 0 0 0;
        font-size: 12px;
        font-weight: 600;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    .metric-card {
        background: var(--bg-card);
        color: var(--text-main);
        padding: 14px 12px;
        border-radius: 14px;
        box-shadow: var(--shadow-card);
        text-align: center;
        margin-bottom: 8px;
        border: 1px solid var(--border-card);
        border-top: 4px solid var(--accent);
    }
    .metric-card h4 {
        color: var(--text-muted) !important;
        margin: 0 0 6px 0;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.4px;
        text-transform: uppercase;
    }
    .metric-card h2 {
        margin: 0;
        font-size: 28px;
        font-weight: 800;
        line-height: 1.15;
    }

    .record-card {
        background: var(--bg-card);
        color: var(--text-main);
        padding: 18px 20px;
        border-radius: 14px;
        box-shadow: var(--shadow-card);
        margin-bottom: 8px;
        border: 1px solid var(--border-card);
        border-left: 4px solid #3b82f6;
    }
    .record-card-overdue {
        background: var(--bg-overdue);
        color: var(--text-main);
        padding: 18px 20px;
        border-radius: 14px;
        box-shadow: var(--shadow-card);
        margin-bottom: 8px;
        border: 1px solid rgba(239, 68, 68, 0.45);
        border-left: 4px solid #ef4444;
    }
    .record-card-noaction {
        background: var(--bg-noaction);
        color: var(--text-main);
        padding: 18px 20px;
        border-radius: 14px;
        box-shadow: var(--shadow-card);
        margin-bottom: 8px;
        border: 1px solid rgba(245, 158, 11, 0.45);
        border-left: 4px solid #f59e0b;
    }
    .record-card h4, .record-card-overdue h4, .record-card-noaction h4 {
        color: var(--text-main) !important;
        font-weight: 700;
    }
    .record-card code, .record-card-overdue code, .record-card-noaction code {
        background-color: var(--code-bg);
        color: var(--accent);
        padding: 2px 7px;
        border-radius: 6px;
        font-weight: 600;
    }
    .rec-comp { color: var(--accent); font-weight: 700; }
    .rec-det { font-size: 13px; color: var(--text-sub); margin-bottom: 6px; }
    .rec-meta { font-size: 12px; color: var(--text-muted); }

    .badge-high { background: #fee2e2; color: #b91c1c; padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; }
    .badge-med { background: #fef3c7; color: #b45309; padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; }
    .badge-low { background: #dcfce7; color: #15803d; padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; }
    .esc-badge { background: #991b1b; color: #ffffff; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; }
    .noact-badge { background: #b45309; color: #ffffff; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; }

    div[role="radiogroup"] {
        background: var(--bg-card);
        padding: 5px;
        border-radius: 12px;
        border: 1px solid var(--border-card);
        box-shadow: var(--shadow-card);
        gap: 4px;
    }
    div[role="radiogroup"] > label {
        border-radius: 9px !important;
        padding: 6px 14px !important;
        font-weight: 600 !important;
    }
    div[role="radiogroup"] > label[data-checked="true"] {
        background: var(--accent-soft) !important;
        color: var(--accent) !important;
        border: 1px solid var(--accent) !important;
    }

    div[data-testid="manage-app-button"],
    .stAppDeployButton,
    #MainMenu, footer {
        display: none !important;
        visibility: hidden !important;
    }
</style>
""", unsafe_allow_html=True)

# Connect Google Sheets (Cached Connection)
@st.cache_resource
def connect_gsheet():
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    client = gspread.authorize(creds)
    sheet = client.open("Rajnandgaon_STP_Database")
    rec_ws = sheet.worksheet("Records")
    hist_ws = sheet.worksheet("History")
    try:
        master_ws = sheet.worksheet("Custom_Master")
    except gspread.WorksheetNotFound:
        master_ws = sheet.add_worksheet(title="Custom_Master", rows=500, cols=5)
        master_ws.append_row(["Field_Type", "Custom_Name", "Created_By", "Created_On"])
    try:
        users_ws = sheet.worksheet("Users")
    except gspread.WorksheetNotFound:
        users_ws = sheet.add_worksheet(title="Users", rows=100, cols=3)
        users_ws.append_row(["ID", "Password", "Role"])
        default_admin_pwd = str(st.secrets.get("APP_PASSWORD", "admin123"))
        users_ws.append_row(["Admin", default_admin_pwd, "Admin"])
    return rec_ws, hist_ws, master_ws, users_ws

records_ws, history_ws, master_ws, users_ws = connect_gsheet()

# Cached Users Loader
@st.cache_data(ttl=60, show_spinner=False)
def load_users_cached():
    raw_vals = users_ws.get_all_values()
    if not raw_vals:
        users_ws.append_row(["ID", "Password", "Role"])
        default_admin_pwd = str(st.secrets.get("APP_PASSWORD", "admin123"))
        users_ws.append_row(["Admin", default_admin_pwd, "Admin"])
        raw_vals = users_ws.get_all_values()

    headers = [h.strip() for h in raw_vals[0]]
    if "Username" in headers and "ID" not in headers:
        headers[headers.index("Username")] = "ID"

    rows = raw_vals[1:]
    if not rows:
        default_admin_pwd = str(st.secrets.get("APP_PASSWORD", "admin123"))
        users_ws.append_row(["Admin", default_admin_pwd, "Admin"])
        rows = [["Admin", default_admin_pwd, "Admin"]]

    padded_rows = [r + [""] * (len(headers) - len(r)) for r in rows]
    df_u = pd.DataFrame(padded_rows, columns=headers)
    for c in ["ID", "Password", "Role"]:
        if c not in df_u.columns:
            df_u[c] = ""
    return df_u[["ID", "Password", "Role"]]

df_users = load_users_cached()

# Role Normalization: Admin -> Admin | Operator -> Operator | Anything else/blank -> Engineer
def resolve_user_role(uid, role_val):
    uid_clean = str(uid).strip().lower()
    r_clean = str(role_val).strip().lower()
    if uid_clean == "admin" or r_clean == "admin":
        return "Admin"
    if r_clean == "operator":
        return "Operator"
    return "Engineer"

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "operator_name" not in st.session_state:
    st.session_state.operator_name = ""
if "user_role" not in st.session_state:
    st.session_state.user_role = "Engineer"
if "session_token" not in st.session_state:
    st.session_state.session_token = ""
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
if "flash_msg" not in st.session_state:
    st.session_state.flash_msg = ""
if "show_pwd_box" not in st.session_state:
    st.session_state.show_pwd_box = False
if "pending_ss_save" not in st.session_state:
    st.session_state.pending_ss_save = ""
if "pending_ss_clear" not in st.session_state:
    st.session_state.pending_ss_clear = False
if "ss_probe_done" not in st.session_state:
    st.session_state.ss_probe_done = False

# Re-validate existing authenticated session against latest Users sheet
if st.session_state.authenticated and st.session_state.session_token:
    validated = validate_server_session(st.session_state.session_token, df_users)
    if validated:
        st.session_state.operator_name, st.session_state.user_role = validated
    else:
        st.session_state.authenticated = False
        st.session_state.operator_name = ""
        st.session_state.user_role = "Engineer"
        st.session_state.session_token = ""

# Handle one-time sessionStorage token handoff after refresh without keeping token in URL
q_sid = st.query_params.get("_sid", "").strip()
if q_sid:
    # Remove _sid from URL immediately so shared URLs never carry a session token
    del st.query_params["_sid"]
    if not st.session_state.authenticated and q_sid != "__NONE__":
        validated = validate_server_session(q_sid, df_users)
        if validated:
            st.session_state.authenticated = True
            st.session_state.operator_name, st.session_state.user_role = validated
            st.session_state.session_token = q_sid
elif not st.session_state.authenticated and not st.session_state.ss_probe_done and not st.session_state.pending_ss_clear:
    st.session_state.ss_probe_done = True
    components.html("""
    <script>
    (function() {
        try {
            const w = window.parent || window;
            const sid = sessionStorage.getItem("pmc_stp_sid") || "";
            if (sid) {
                const url = new URL(w.location.href);
                if (url.searchParams.get("_sid") !== sid) {
                    url.searchParams.set("_sid", sid);
                    w.location.replace(url.toString());
                }
            }
        } catch (e) {}
    })();
    </script>
    """, height=0)

# Write or clear sessionStorage token in current tab
if st.session_state.pending_ss_save:
    save_sid = st.session_state.pending_ss_save
    st.session_state.pending_ss_save = ""
    components.html(f"""
    <script>
    try {{
        const w = window.parent || window;
        w.sessionStorage.setItem("pmc_stp_sid", {save_sid!r});
    }} catch (e) {{}}
    </script>
    """, height=0)

if st.session_state.pending_ss_clear:
    st.session_state.pending_ss_clear = False
    components.html("""
    <script>
    try {
        const w = window.parent || window;
        w.sessionStorage.removeItem("pmc_stp_sid");
    } catch (e) {}
    </script>
    """, height=0)

# Text-Input ID & Individual Password Login Screen
if not st.session_state.authenticated:
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("""
        <div class="top-header-box" style="margin-bottom:14px;">
            <div class="top-header-title">🏗️ PMC Digital Control Room</div>
            <div class="top-header-sub">Rajnandgaon Sewage Treatment Plan (15 Yrs O&M)</div>
        </div>
        """, unsafe_allow_html=True)

        with st.form("login_form", clear_on_submit=False):
            op_id = st.text_input("ID", placeholder="Apna User ID likhein")
            pwd = st.text_input("Password", type="password", placeholder="Apna Password likhein")
            submitted = st.form_submit_button("Login", use_container_width=True, type="primary")

            if submitted:
                if not op_id.strip():
                    st.warning("Kripya apna ID likhein!")
                elif not pwd:
                    st.warning("Kripya Password likhein!")
                else:
                    matched = df_users[df_users["ID"].astype(str).str.strip().str.lower() == op_id.strip().lower()]
                    if matched.empty:
                        st.error("Galat ID! Kripya sahi User ID dalein.")
                    else:
                        u_row = matched.iloc[0]
                        stored_pwd = str(u_row["Password"]).strip()
                        if pwd == stored_pwd:
                            exact_uid = str(u_row["ID"]).strip()
                            resolved_role = resolve_user_role(exact_uid, u_row["Role"])
                            tok = create_server_session(exact_uid, stored_pwd, resolved_role)
                            st.session_state.authenticated = True
                            st.session_state.operator_name = exact_uid
                            st.session_state.user_role = resolved_role
                            st.session_state.session_token = tok
                            st.session_state.pending_ss_save = tok
                            st.session_state.ss_probe_done = True
                            st.rerun()
                        else:
                            st.error("Galat Password! Apna personal password dalein.")

        components.html("""
        <script>
        (function() {
            const doc = window.parent.document;
            function bindJump() {
                const idInput = doc.querySelector('input[aria-label="ID"]');
                const pwdInput = doc.querySelector('input[aria-label="Password"]');
                if (idInput && pwdInput && !idInput.dataset.focusBound) {
                    idInput.dataset.focusBound = "true";
                    idInput.addEventListener('keydown', function(e) {
                        if (e.key === 'Enter' || (e.key === 'Tab' && !e.shiftKey)) {
                            e.preventDefault();
                            e.stopImmediatePropagation();
                            pwdInput.focus();
                        }
                    }, true);
                }
            }
            bindJump();
            const obs = new MutationObserver(bindJump);
            obs.observe(doc.body, { childList: true, subtree: true });
        })();
        </script>
        """, height=0)
    st.stop()

BASE_COMPS = ["15 MLD STP", "26 MLD STP", "Both (15 MLD & 26 MLD STP)", "Sewer Network"]
IGNORED_STAGES = {
    "Revise / Reminder Letter Sent",
    "Approved / Closed",
    "Rejected",
    "Submitted / Pending",
    "Letter / Case Initiated",
    "Status Updated",
    "General",
    "Other"
}

def _parse_sheet_values(raw_vals, expected_cols, ws):
    if not raw_vals:
        ws.append_row(expected_cols)
        return pd.DataFrame(columns=expected_cols)
    headers = [h.strip() for h in raw_vals[0]]
    rows = raw_vals[1:]
    if not rows:
        df_empty = pd.DataFrame(columns=headers)
    else:
        padded = [r + [""] * (len(headers) - len(r)) for r in rows]
        df_empty = pd.DataFrame(padded, columns=headers)
    for c in expected_cols:
        if c not in df_empty.columns:
            df_empty[c] = ""
    return df_empty

@st.cache_data(ttl=20, show_spinner=False)
def load_all_sheets_cached():
    rec_cols = ["ID", "Component", "Category_Dept", "Letter_No", "Subject", "Extra_Details", "Issue_Date", "Reminder_Days", "Reminder_Count", "Status", "Priority", "Last_Action_Date", "Drive_Link", "Updated_By"]
    hist_cols = ["Record_ID", "Update_Date", "Stage_Title", "Remarks", "Operator_Name"]
    mast_cols = ["Field_Type", "Custom_Name", "Created_By", "Created_On"]

    df_r = _parse_sheet_values(records_ws.get_all_values(), rec_cols, records_ws)
    df_h = _parse_sheet_values(history_ws.get_all_values(), hist_cols, history_ws)
    df_m = _parse_sheet_values(master_ws.get_all_values(), mast_cols, master_ws)

    if not df_r.empty and "ID" in df_r.columns:
        df_r["ID"] = pd.to_numeric(df_r["ID"], errors="coerce").fillna(0).astype(int)
    if not df_h.empty and "Record_ID" in df_h.columns:
        df_h["Record_ID"] = pd.to_numeric(df_h["Record_ID"], errors="coerce").fillna(0).astype(int)

    return df_r, df_h, df_m

def clear_data_cache():
    load_all_sheets_cached.clear()

raw_r, raw_h, raw_m = load_all_sheets_cached()
df_rec = raw_r.copy()
df_hist = raw_h.copy()
df_mast = raw_m.copy()

if not df_rec.empty:
    df_rec["Rem_Days_Int"] = 5
    df_rec["Rem_Count_Int"] = 0
    df_rec["Days_Elapsed"] = 0
    df_rec["Is_Overdue"] = False
    df_rec["Is_No_Action"] = False

def register_custom_master(field_type, custom_name, creator, created_on):
    clean_val = str(custom_name).strip()
    if not clean_val or clean_val == "Other":
        return False
    if field_type == "Project Component" and clean_val in BASE_COMPS:
        return False
    if field_type == "Action / Status" and (clean_val in IGNORED_STAGES or clean_val.startswith("Revise / Reminder Letter Sent")):
        return False

    if not df_mast.empty:
        exists = df_mast[(df_mast["Field_Type"].astype(str).str.strip() == field_type) & (df_mast["Custom_Name"].astype(str).str.strip().str.lower() == clean_val.lower())]
        if not exists.empty:
            return False

    master_ws.append_row([field_type, clean_val, creator, created_on])
    clear_data_cache()
    return True

# Run one-time backfill only once per session
if "backfill_done" not in st.session_state:
    st.session_state.backfill_done = True
    if not df_rec.empty:
        existing_pairs = set()
        if not df_mast.empty:
            for _, m in df_mast.iterrows():
                existing_pairs.add((str(m["Field_Type"]).strip(), str(m["Custom_Name"]).strip().lower()))

        new_master_rows = []
        for _, r in df_rec.iterrows():
            c_val = str(r["Component"]).strip()
            if c_val and c_val not in BASE_COMPS and c_val != "Other" and ("Project Component", c_val.lower()) not in existing_pairs:
                new_master_rows.append(["Project Component", c_val, str(r["Updated_By"]) or "Unknown", str(r["Issue_Date"])])
                existing_pairs.add(("Project Component", c_val.lower()))

            cat_val = str(r["Category_Dept"]).strip()
            if cat_val and cat_val not in IGNORED_STAGES and ("Category / Department", cat_val.lower()) not in existing_pairs:
                new_master_rows.append(["Category / Department", cat_val, str(r["Updated_By"]) or "Unknown", str(r["Issue_Date"])])
                existing_pairs.add(("Category / Department", cat_val.lower()))

        if not df_hist.empty:
            for _, h in df_hist.iterrows():
                act_val = str(h["Stage_Title"]).strip()
                if act_val and act_val not in IGNORED_STAGES and not act_val.startswith("Revise / Reminder Letter Sent") and ("Action / Status", act_val.lower()) not in existing_pairs:
                    new_master_rows.append(["Action / Status", act_val, str(h["Operator_Name"]).strip() or "Unknown", str(h["Update_Date"]).strip()])
                    existing_pairs.add(("Action / Status", act_val.lower()))

        if new_master_rows:
            master_ws.append_rows(new_master_rows)
            clear_data_cache()
            raw_r, raw_h, raw_m = load_all_sheets_cached()
            df_rec = raw_r.copy()
            df_hist = raw_h.copy()
            df_mast = raw_m.copy()
            if not df_rec.empty:
                df_rec["Rem_Days_Int"] = 5
                df_rec["Rem_Count_Int"] = 0
                df_rec["Days_Elapsed"] = 0
                df_rec["Is_Overdue"] = False
                df_rec["Is_No_Action"] = False

STATUS_PROGRESS = {
    "Submitted / Pending": 20,
    "Revise / Reminder Letter Sent": 45,
    "Approved / Closed": 100,
    "Rejected": 100
}

current_role = st.session_state.user_role

# Command Header Strip with Title, Greeting, Role Badge, Live IST Clock & Actions
h1, h2, h3, h4 = st.columns([4.1, 0.9, 0.65, 0.75])
with h1:
    st.markdown("""
    <div class="top-header-box">
        <div class="top-header-title">🏗️ Rajnandgaon Sewage Treatment Plan (15 Yrs O&M)</div>
        <div class="top-header-sub">PMC Digital Control Room • Live Case &amp; Action Monitoring</div>
    </div>
    """, unsafe_allow_html=True)
    components.html(f"""
    <style>
        body {{ margin: 0; padding: 0; background: transparent; }}
        .hdr-bar {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: #1e293b; font-size: 13.5px; display: flex; flex-wrap: wrap;
            align-items: center; gap: 8px; padding: 6px 2px 0 2px;
        }}
        .role-chip {{
            background: #dbeafe; color: #1d4ed8; padding: 2px 9px;
            border-radius: 999px; font-size: 11.5px; font-weight: 700;
        }}
        .clk-pill {{
            background: #ffffff; color: #0f172a; padding: 3px 10px;
            border-radius: 8px; font-weight: 600; font-size: 12px;
            border: 1px solid #cbd5e1;
        }}
        @media (prefers-color-scheme: dark) {{
            .hdr-bar {{ color: #e2e8f0; }}
            .role-chip {{ background: #1e3a8a; color: #93c5fd; }}
            .clk-pill {{ background: #131b2e; color: #f8fafc; border: 1px solid #243049; }}
        }}
    </style>
    <div class="hdr-bar">
        <span>👋 <b>Hello {st.session_state.operator_name} Sir!</b></span>
        <span class="role-chip">{current_role}</span>
        <span style="color: #94a3b8;">•</span>
        <span id="live-ist-clock" class="clk-pill">Loading IST time...</span>
    </div>
    <script>
    function updateISTClock() {{
        const now = new Date();
        const datePart = now.toLocaleDateString('en-IN', {{
            timeZone: 'Asia/Kolkata',
            weekday: 'long',
            day: '2-digit',
            month: 'short',
            year: 'numeric'
        }});
        const timePart = now.toLocaleTimeString('en-IN', {{
            timeZone: 'Asia/Kolkata',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: true
        }}).toUpperCase();
        document.getElementById('live-ist-clock').innerHTML = '📅 ' + datePart + ' &nbsp;|&nbsp; 🕒 ' + timePart + ' IST';
    }}
    updateISTClock();
    setInterval(updateISTClock, 1000);
    </script>
    """, height=36)
with h2:
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    if st.button("🔑 Password", use_container_width=True, help="Apna personal password badlein"):
        st.session_state.show_pwd_box = not st.session_state.show_pwd_box
with h3:
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    if st.button("🔄 Sync", use_container_width=True, help="Google Sheet se latest data refresh karein"):
        clear_data_cache()
        load_users_cached.clear()
        st.rerun()
with h4:
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    if st.button("🔒 Logout", use_container_width=True):
        revoke_server_session(st.session_state.session_token)
        st.session_state.authenticated = False
        st.session_state.operator_name = ""
        st.session_state.user_role = "Engineer"
        st.session_state.session_token = ""
        st.session_state.show_pwd_box = False
        st.session_state.pending_ss_clear = True
        st.session_state.ss_probe_done = False
        st.rerun()

# Self-Service Change Password Box
if st.session_state.show_pwd_box:
    with st.container(border=True):
        st.markdown(f"#### 🔑 Change My Password (`{st.session_state.operator_name}`)")
        with st.form("change_own_pwd_form", clear_on_submit=True):
            pc1, pc2, pc3 = st.columns(3)
            old_pwd_in = pc1.text_input("Current (Purana) Password *", type="password")
            new_pwd_in = pc2.text_input("New (Naya) Password *", type="password")
            conf_pwd_in = pc3.text_input("Confirm New Password *", type="password")

            b_col1, b_col2 = st.columns([1, 4])
            save_pwd_btn = b_col1.form_submit_button("💾 Save Password", type="primary", use_container_width=True)
            cancel_pwd_btn = b_col2.form_submit_button("✖ Close")

            if cancel_pwd_btn:
                st.session_state.show_pwd_box = False
                st.rerun()

            if save_pwd_btn:
                if not old_pwd_in or not new_pwd_in or not conf_pwd_in:
                    st.error("Teeno password fields bharna zaroori hai!")
                elif new_pwd_in.strip() != conf_pwd_in.strip():
                    st.error("New Password aur Confirm Password match nahi kar rahe hain!")
                elif len(new_pwd_in.strip()) < 3:
                    st.warning("Password kam se kam 3 characters ka rakhein.")
                else:
                    all_u_rows = users_ws.get_all_values()
                    headers_u = [h.strip() for h in all_u_rows[0]] if all_u_rows else ["ID", "Password", "Role"]
                    id_col_idx = headers_u.index("ID") if "ID" in headers_u else (headers_u.index("Username") if "Username" in headers_u else 0)
                    pwd_col_idx = headers_u.index("Password") if "Password" in headers_u else 1

                    target_row = None
                    current_stored_pwd = ""
                    for r_idx, r_vals in enumerate(all_u_rows[1:], start=2):
                        if len(r_vals) > id_col_idx and r_vals[id_col_idx].strip().lower() == st.session_state.operator_name.strip().lower():
                            target_row = r_idx
                            current_stored_pwd = r_vals[pwd_col_idx].strip() if len(r_vals) > pwd_col_idx else ""
                            break

                    if target_row is None:
                        st.error("Google Sheet mein aapki User ID nahi mili!")
                    elif old_pwd_in != current_stored_pwd:
                        st.error("Current (Purana) Password galat hai!")
                    else:
                        clean_new_pwd = new_pwd_in.strip()
                        users_ws.update_cell(target_row, pwd_col_idx + 1, clean_new_pwd)
                        load_users_cached.clear()
                        revoke_server_session(st.session_state.session_token)
                        new_tok = create_server_session(st.session_state.operator_name, clean_new_pwd, current_role)
                        st.session_state.session_token = new_tok
                        st.session_state.pending_ss_save = new_tok
                        st.session_state.show_pwd_box = False
                        st.session_state.flash_msg = f"✅ {st.session_state.operator_name} Sir, aapka naya password Google Sheet mein update ho gaya hai!"
                        st.rerun()

# Calculate Reminders, In Progress (<5 days) vs No Action (5+ days)
total_cnt = len(df_rec)
in_progress_cnt = 0
no_action_cnt = 0
approved_cnt = 0
overdue_list = []

if not df_rec.empty:
    today_naive = now_ist().replace(tzinfo=None)
    for idx, row in df_rec.iterrows():
        raw_rem = str(row.get("Reminder_Days", "")).strip()
        rem_days = int(raw_rem) if raw_rem.isdigit() else 5
        raw_cnt = str(row.get("Reminder_Count", "")).strip()
        rem_cnt = int(raw_cnt) if raw_cnt.isdigit() else 0
        df_rec.at[idx, "Rem_Days_Int"] = rem_days
        df_rec.at[idx, "Rem_Count_Int"] = rem_cnt

        status_val = str(row.get("Status", "")).strip()
        if status_val == "Approved / Closed":
            approved_cnt += 1
            df_rec.at[idx, "Days_Elapsed"] = 0
            df_rec.at[idx, "Is_Overdue"] = False
            df_rec.at[idx, "Is_No_Action"] = False
        elif status_val != "Rejected":
            try:
                ref_raw = str(row.get("Last_Action_Date", "")).strip() or str(row.get("Issue_Date", "")).strip()
                date_only_part = ref_raw[:10]
                days = max(0, (today_naive - datetime.strptime(date_only_part, "%Y-%m-%d")).days)
                df_rec.at[idx, "Days_Elapsed"] = days

                if days >= 5:
                    no_action_cnt += 1
                    df_rec.at[idx, "Is_No_Action"] = True
                else:
                    in_progress_cnt += 1
                    df_rec.at[idx, "Is_No_Action"] = False

                if rem_days > 0 and days >= rem_days:
                    df_rec.at[idx, "Is_Overdue"] = True
                    overdue_list.append({
                        "ID": row.get("ID", ""),
                        "Component": row.get("Component", ""),
                        "Category_Dept": row.get("Category_Dept", ""),
                        "Letter_No": row.get("Letter_No", ""),
                        "Subject": row.get("Subject", ""),
                        "Rem_Count_Int": rem_cnt,
                        "Days_Elapsed": days,
                        "Rem_Days_Int": rem_days
                    })
                else:
                    df_rec.at[idx, "Is_Overdue"] = False
            except Exception:
                in_progress_cnt += 1
                df_rec.at[idx, "Days_Elapsed"] = 0
                df_rec.at[idx, "Is_Overdue"] = False
                df_rec.at[idx, "Is_No_Action"] = False
        else:
            df_rec.at[idx, "Days_Elapsed"] = 0
            df_rec.at[idx, "Is_Overdue"] = False
            df_rec.at[idx, "Is_No_Action"] = False

# Bento Top KPI Cards
k1, k2, k3, k4, k5 = st.columns(5)
k1.markdown(f"<div class='metric-card' style='border-top-color:#3b82f6;'><h4>📄 Total Cases</h4><h2 style='color:#3b82f6;'>{total_cnt}</h2></div>", unsafe_allow_html=True)
k2.markdown(f"<div class='metric-card' style='border-top-color:#0ea5e9;'><h4>⏳ In Progress</h4><h2 style='color:#0ea5e9;'>{in_progress_cnt}</h2></div>", unsafe_allow_html=True)
k3.markdown(f"<div class='metric-card' style='border-top-color:#f59e0b;'><h4>⚠️ No Action (5d+)</h4><h2 style='color:#f59e0b;'>{no_action_cnt}</h2></div>", unsafe_allow_html=True)
k4.markdown(f"<div class='metric-card' style='border-top-color:#ef4444;'><h4>🚨 Revise Due</h4><h2 style='color:#ef4444;'>{len(overdue_list)}</h2></div>", unsafe_allow_html=True)
k5.markdown(f"<div class='metric-card' style='border-top-color:#10b981;'><h4>✅ Approved</h4><h2 style='color:#10b981;'>{approved_cnt}</h2></div>", unsafe_allow_html=True)

# Reminder Alert Banner
if overdue_list:
    with st.expander(f"🚨 REMINDER ALERT: {len(overdue_list)} Cases par tay samay mein action nahi hua (Revise Letter bhejein!)", expanded=True):
        for r in overdue_list:
            esc_txt = f"Reminder #{int(r.get('Rem_Count_Int', 0)) + 1} Due"
            st.error(f"**#{r.get('ID', '')} [{r.get('Component', '')}] {r.get('Category_Dept', '')}** — `{r.get('Letter_No', '')}` ({r.get('Subject', '')}) | **{esc_txt}** • Beete: **{int(r.get('Days_Elapsed', 0))}/{int(r.get('Rem_Days_Int', 5))} din**")

# Role-Based Navigation Bar
if current_role == "Admin":
    TAB_LIST = [
        "📋 Live Tracking & WhatsApp",
        "➕ Add Any Detail / Letter",
        "📨 Update Action / Revise Letter",
        "🛠️ Data Correction"
    ]
elif current_role == "Operator":
    TAB_LIST = [
        "📋 Live Tracking & WhatsApp",
        "➕ Add Any Detail / Letter",
        "📨 Update Action / Revise Letter"
    ]
else:
    TAB_LIST = [
        "📋 Live Tracking & WhatsApp"
    ]

if st.session_state.active_tab not in TAB_LIST:
    st.session_state.active_tab = TAB_LIST[0]

if len(TAB_LIST) > 1:
    selected_tab = st.radio(
        "Navigation",
        TAB_LIST,
        index=TAB_LIST.index(st.session_state.active_tab),
        horizontal=True,
        label_visibility="collapsed"
    )
    if selected_tab != st.session_state.active_tab:
        st.session_state.active_tab = selected_tab
        st.rerun()
else:
    st.markdown("#### 📋 Live Tracking & WhatsApp *(View-Only Mode)*")

st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)

if st.session_state.flash_msg:
    st.success(st.session_state.flash_msg)
    st.session_state.flash_msg = ""

def get_master_list(field_type):
    if df_mast.empty:
        return []
    vals = df_mast[df_mast["Field_Type"].astype(str).str.strip() == field_type]["Custom_Name"].astype(str).str.strip().tolist()
    return [v for v in vals if v and v != "Other"]

# TAB 1: LIVE TRACKING FEED
if st.session_state.active_tab == "📋 Live Tracking & WhatsApp":
    if df_rec.empty:
        st.info("Abhi koi record nahi hai.")
    else:
        f1, f2, f3 = st.columns([2, 1, 1])
        search_q = f1.text_input("🔍 Search (Road, Railway, Land, Drawing, Letter No):")
        comp_options_filter = ["All"] + sorted(list(set(BASE_COMPS + get_master_list("Project Component") + [x for x in df_rec["Component"].astype(str).unique().tolist() if x.strip()])))
        comp_f = f2.selectbox("Component:", comp_options_filter)
        status_f = f3.selectbox("Filter:", [
            "All",
            "⏳ In Progress (< 5 Days)",
            "⚠️ No Action (5+ Days)",
            "🚨 Reminder / Revise Due Only",
            "Approved / Closed"
        ])

        filtered = df_rec.copy()
        if comp_f != "All":
            filtered = filtered[filtered["Component"] == comp_f]
        if status_f == "⏳ In Progress (< 5 Days)":
            filtered = filtered[(~filtered["Status"].isin(["Approved / Closed", "Rejected"])) & (filtered["Is_No_Action"] == False)]
        elif status_f == "⚠️ No Action (5+ Days)":
            filtered = filtered[filtered["Is_No_Action"] == True]
        elif status_f == "🚨 Reminder / Revise Due Only":
            filtered = filtered[filtered["Is_Overdue"] == True]
        elif status_f == "Approved / Closed":
            filtered = filtered[filtered["Status"] == "Approved / Closed"]
        if search_q:
            q_low = search_q.lower()
            filtered = filtered[filtered.apply(lambda r: q_low in " ".join(r.astype(str).values).lower(), axis=1)]

        for _, row in filtered.iloc[::-1].iterrows():
            prio_cls = "badge-high" if row["Priority"] == "High" else ("badge-med" if row["Priority"] == "Medium" else "badge-low")
            if row.get("Is_Overdue", False):
                card_cls = "record-card-overdue"
            elif row.get("Is_No_Action", False):
                card_cls = "record-card-noaction"
            else:
                card_cls = "record-card"

            prog = STATUS_PROGRESS.get(row["Status"], 60 if row["Status"] not in ["Approved / Closed", "Rejected"] else 100)
            rem_cnt = int(row.get("Rem_Count_Int", 0))
            rem_d = int(row.get("Rem_Days_Int", 5))
            days_el = int(row.get("Days_Elapsed", 0))

            esc_html = f"<span class='esc-badge'>Escalation: Reminder #{rem_cnt} Sent</span> " if rem_cnt > 0 else ""
            noact_html = f"<span class='noact-badge'>⚠️ No Action ({days_el}d)</span> " if row.get("Is_No_Action", False) else ""

            if row["Status"] == "Approved / Closed":
                rem_badge = "<span style='color:#10b981;font-weight:bold;'>✅ Completed / Closed</span>"
            elif row["Status"] == "Rejected":
                rem_badge = "<span style='color:#ef4444;font-weight:bold;'>❌ Rejected</span>"
            elif rem_d == 0:
                rem_badge = f"<span style='color:#94a3b8;'>🔕 No Reminder Set ({days_el} din se koi update nahi)</span>"
            elif row.get("Is_Overdue", False):
                rem_badge = f"<span style='color:#ef4444;font-weight:bold;'>🚨 REMINDER #{rem_cnt+1} DUE! ({days_el}/{rem_d} din — Revise Letter bhejein)</span>"
            else:
                rem_badge = f"<span style='color:#10b981;'>⏰ Reminder: {rem_d} din ({days_el} din beete)</span>"

            st.markdown(f"""
            <div class='{card_cls}'>
                <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;'>
                    <span><b>#{row['ID']}</b> &nbsp;|&nbsp; <span class='rec-comp'>{row['Component']}</span> &nbsp;•&nbsp; <b>{row['Category_Dept']}</b> &nbsp;•&nbsp; Ref: <code>{row['Letter_No'] or 'N/A'}</code></span>
                    <div>{noact_html}{esc_html}<span class='{prio_cls}'>{row['Priority']}</span></div>
                </div>
                <h4 style='margin:8px 0 5px 0;'>{row['Subject'] or 'General Record'}</h4>
                <div class='rec-det'><b>Details / Location:</b> {row['Extra_Details'] or 'N/A'}</div>
                <div class='rec-meta'>Issued: <b>{row['Issue_Date']}</b> &nbsp;|&nbsp; Last Action: <b>{row['Last_Action_Date']}</b> &nbsp;|&nbsp; Status: <b>{row['Status']}</b> &nbsp;|&nbsp; By: <i>{row['Updated_By']}</i></div>
                <div style='font-size:13px; margin-top:5px;'>{rem_badge}</div>
            </div>
            """, unsafe_allow_html=True)
            st.progress(prog / 100)

            wa_msg = (f"*Rajnandgaon STP PMC Update*\n"
                      f"*Component:* {row['Component']}\n"
                      f"*Dept:* {row['Category_Dept']}\n"
                      f"*Letter No:* {row['Letter_No'] or 'N/A'}\n"
                      f"*Subject:* {row['Subject'] or 'General Record'}\n"
                      f"*Current Status:* {row['Status']} (Last Update: {row['Last_Action_Date']})\n"
                      f"*Details:* {row['Extra_Details']}")
            wa_url = f"https://wa.me/?text={urllib.parse.quote(wa_msg)}"

            col_exp, col_wa = st.columns([4, 1])
            with col_exp:
                title_lbl = row['Subject'] if str(row['Subject']).strip() else "General Record"
                ref_lbl = f" ({row['Letter_No']})" if str(row['Letter_No']).strip() and str(row['Letter_No']).strip() != "N/A" else ""
                with st.expander(f"📂 {title_lbl}{ref_lbl} — Timeline & Document"):
                    if row["Drive_Link"]:
                        st.markdown(f"📎 **[Scanned Letter / Document Kholne Ke Liye Yahan Click Karein]({row['Drive_Link']})**")
                    item_hist = df_hist[df_hist["Record_ID"] == row["ID"]]
                    for i, (_, h) in enumerate(item_hist.iterrows()):
                        dot = "🟢" if i == len(item_hist) - 1 else "⚪"
                        op_tag = f" *(by {h['Operator_Name']})*" if "Operator_Name" in h and h["Operator_Name"] else ""
                        st.markdown(f"{dot} **{h['Update_Date']} — {h['Stage_Title']}**{op_tag}  \n&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;↳ *{h['Remarks']}*")
            with col_wa:
                st.link_button("📲 WhatsApp", wa_url, use_container_width=True)

# TAB 2: ADD ANY DETAIL / LETTER
elif st.session_state.active_tab == "➕ Add Any Detail / Letter":
    if current_role not in ["Admin", "Operator"]:
        st.error("⛔ Access Denied: Aapko sirf Live Tracking dekhne ki permission hai.")
        st.stop()

    with st.container(border=True):
        st.markdown("#### ➕ Naya Clearance, Land Issue, Drawing, ya Letter Record Dalein")

        saved_comps = [c for c in get_master_list("Project Component") if c not in BASE_COMPS]
        all_comp_options = BASE_COMPS + saved_comps + ["Other"]

        saved_cats = get_master_list("Category / Department")
        all_cat_options = saved_cats + ["Other"]

        c1, c2, c3 = st.columns(3)
        comp_choice = c1.selectbox("Project Component *", all_comp_options, key="add_comp_sel")
        cat_choice = c2.selectbox("Category / Department *", all_cat_options, key="add_cat_sel")
        prio = c3.selectbox("Priority Level", ["High", "Medium", "Normal"], key="add_prio_sel")

        custom_comp = ""
        custom_cat = ""
        if comp_choice == "Other" or cat_choice == "Other":
            cc1, cc2 = st.columns(2)
            if comp_choice == "Other":
                custom_comp = cc1.text_input("Naya Project Component Naam Likhein *", placeholder="e.g. SPS-1 / Rising Main")
            if cat_choice == "Other":
                custom_cat = cc2.text_input("Naya Category / Department Naam Likhein *", placeholder="e.g. NHAI / Railway / Land Clearance")

        c4, c5, c6 = st.columns(3)
        today_date = now_ist().date()
        l_no = c4.text_input("Letter / File / Drawing Reference No", key="add_lno")
        i_date = c5.date_input("Submission / Issue Date", value=today_date, max_value=today_date, key="add_idate")
        rem_days = c6.number_input("Reminder Kitne Din Baad? (0 = No Reminder)", min_value=0, max_value=90, value=5, step=1, key="add_rem")

        subj = st.text_input("File / Subject Ka Naam", key="add_subj")
        extra_det = st.text_area("Koi Bhi Extra Details (Chainage, Khasra No, Encroachment details, Officer name aadi):", key="add_det")
        d_link = st.text_input("Google Drive Scanned PDF / Photo Link (Optional)", key="add_link")

        if st.button("✅ Save Record", type="primary"):
            final_comp = custom_comp.strip() if comp_choice == "Other" else comp_choice
            final_cat = custom_cat.strip() if cat_choice == "Other" else cat_choice

            if not final_comp:
                st.error("Kripya naya Project Component naam likhein!")
            elif not final_cat:
                st.error("Kripya naya Category / Department naam likhein!")
            else:
                new_id = 1 if df_rec.empty else int(df_rec["ID"].max()) + 1
                curr_time_str = now_ist().strftime("%I:%M %p")
                d_str_only = i_date.strftime("%Y-%m-%d")
                d_str_with_time = f"{d_str_only} ({curr_time_str})"
                final_lno = l_no.strip() if l_no.strip() else "N/A"
                final_subj = subj.strip() if subj.strip() else f"{final_cat} - Entry #{new_id}"
                rem_note = "No reminder set." if int(rem_days) == 0 else f"Submitted with {rem_days}-day reminder."

                if comp_choice == "Other":
                    register_custom_master("Project Component", final_comp, st.session_state.operator_name, d_str_with_time)
                if cat_choice == "Other":
                    register_custom_master("Category / Department", final_cat, st.session_state.operator_name, d_str_with_time)

                records_ws.append_row([new_id, final_comp, final_cat, final_lno, final_subj, extra_det.strip(), d_str_only, int(rem_days), 0, "Submitted / Pending", prio, d_str_with_time, d_link.strip(), st.session_state.operator_name])
                history_ws.append_row([new_id, d_str_with_time, "Letter / Case Initiated", f"{rem_note} {extra_det.strip()}".strip(), st.session_state.operator_name])

                clear_data_cache()
                st.session_state.flash_msg = f"✅ Record #{new_id} ({final_subj}) successfully save ho gaya!"
                st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
                st.rerun()

# TAB 3: UPDATE ACTION OR SEND REVISE LETTER
elif st.session_state.active_tab == "📨 Update Action / Revise Letter":
    if current_role not in ["Admin", "Operator"]:
        st.error("⛔ Access Denied: Aapko sirf Live Tracking dekhne ki permission hai.")
        st.stop()

    if df_rec.empty:
        st.info("Update karne ke liye koi record nahi hai.")
    else:
        with st.container(border=True):
            st.markdown("#### 📨 Update Action / Revise Letter")
            upd_id = st.selectbox("Case / File Chunein:", df_rec["ID"].tolist(),
                                  format_func=lambda x: f"#{x} | [{df_rec[df_rec['ID']==x]['Component'].values[0]} - {df_rec[df_rec['ID']==x]['Category_Dept'].values[0]}] {df_rec[df_rec['ID']==x]['Letter_No'].values[0]} — {df_rec[df_rec['ID']==x]['Subject'].values[0]}",
                                  key="upd_case_sel")
            sel_curr = df_rec[df_rec["ID"] == upd_id].iloc[0]
            curr_rem_cnt = int(sel_curr.get("Rem_Count_Int", 0))
            curr_rem_days = int(sel_curr.get("Rem_Days_Int", 5))
            st.caption(f"Current Status: **{sel_curr['Status']}** | Reminders Sent Till Date: **{curr_rem_cnt}**")

            base_actions = [
                "Revise / Reminder Letter Sent (Action nahi hone par)",
                "Approved / Closed (Kaam Pura Hua)",
                "Rejected"
            ]
            saved_actions = get_master_list("Action / Status")
            all_action_options = base_actions + saved_actions + ["Other"]

            c1, c2, c3 = st.columns(3)
            today_date = now_ist().date()
            action_type = c1.selectbox("Kya Action Lena Hai? *", all_action_options, key="upd_action_sel")
            u_date = c2.date_input("Action / Letter Date", value=today_date, max_value=today_date, key="upd_date_sel")

            is_closed = ("Approved / Closed" in action_type) or (action_type == "Rejected")
            if not is_closed:
                new_rem_days = c3.number_input("Agla Reminder Kitne Din Baad? (0 = No Reminder)", min_value=0, max_value=90, value=curr_rem_days, step=1, key="upd_rem_days")
            else:
                new_rem_days = 0

            custom_action = ""
            if action_type == "Other":
                custom_action = st.text_input("Naya Action / Status Naam Likhein *", placeholder="e.g. Site Survey Completed / File Forwarded to SE", key="upd_custom_act")

            rev_letter_no = st.text_input("Naya Revise Letter No (Agar Revise/Reminder letter bhej rahe hain toh likhein):", key="upd_rev_no")
            u_rem = st.text_area("Action / Response Details (Kya jawab mila ya revise letter mein kya bheja?) *", key="upd_remarks")

            if st.button("Submit", type="primary"):
                if action_type == "Other" and not custom_action.strip():
                    st.error("Kripya naya Action / Status naam likhein!")
                elif not u_rem.strip():
                    st.error("Details likhna zaroori hai!")
                else:
                    curr_time_str = now_ist().strftime("%I:%M %p")
                    d_str_with_time = f"{u_date.strftime('%Y-%m-%d')} ({curr_time_str})"

                    cell = records_ws.find(str(upd_id), in_column=1)
                    is_revise = "Revise" in action_type
                    new_rem_cnt = curr_rem_cnt + 1 if is_revise else curr_rem_cnt

                    if action_type == "Other":
                        clean_status = custom_action.strip()
                        register_custom_master("Action / Status", clean_status, st.session_state.operator_name, d_str_with_time)
                    elif is_revise:
                        clean_status = "Revise / Reminder Letter Sent"
                    elif "Approved" in action_type:
                        clean_status = "Approved / Closed"
                    else:
                        clean_status = action_type.split(" (")[0]

                    records_ws.update(f"H{cell.row}:N{cell.row}", [[
                        int(new_rem_days),
                        int(new_rem_cnt),
                        clean_status,
                        sel_curr["Priority"],
                        d_str_with_time,
                        sel_curr["Drive_Link"],
                        st.session_state.operator_name
                    ]])

                    stage_label = f"{clean_status} #{new_rem_cnt} ({rev_letter_no.strip()})" if (is_revise and rev_letter_no.strip()) else (f"{clean_status} #{new_rem_cnt}" if is_revise else clean_status)
                    history_ws.append_row([upd_id, d_str_with_time, stage_label, u_rem.strip(), st.session_state.operator_name])

                    clear_data_cache()
                    st.session_state.flash_msg = f"✅ Case #{upd_id} ki timeline update ho gayi! ({d_str_with_time})"
                    st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
                    st.rerun()

# TAB 4: DATA CORRECTION (Restricted strictly to Admin)
elif st.session_state.active_tab == "🛠️ Data Correction":
    if current_role != "Admin":
        st.error("⛔ Access Denied: Data Correction ka permission sirf Admin ko hai.")
        st.stop()

    st.markdown("#### 🛠️ Custom Saved Options Management (Create • Rename • Delete)")
    st.caption("Yahan aap 'Other' ke sabhi custom Component, Category/Department, aur Action/Status ko naya bana (Create), Rename, ya Delete kar sakte hain.")

    with st.expander("➕ Naya Custom Option Create Karein (Project Component / Category / Action)", expanded=True):
        cr1, cr2, cr3 = st.columns([2, 3, 1])
        new_field_type = cr1.selectbox(
            "Field Type Chunein:",
            ["Project Component", "Category / Department", "Action / Status"],
            key="dc_create_type"
        )
        new_custom_name = cr2.text_input(
            "Naya Custom Naam Likhein:",
            placeholder="e.g. NHAI / Railway / SPS-1 / Site Inspection Done",
            key="dc_create_name"
        )
        cr3.markdown("<br>", unsafe_allow_html=True)
        if cr3.button("➕ Create", type="primary", use_container_width=True):
            clean_create = new_custom_name.strip()
            if not clean_create:
                st.error("Kripya naam likhein!")
            else:
                ts_now = now_ist().strftime("%Y-%m-%d (%I:%M %p)")
                added = register_custom_master(new_field_type, clean_create, st.session_state.operator_name, ts_now)
                if added:
                    st.success(f"✅ '{clean_create}' ko **{new_field_type}** list mein permanently add kar diya gaya hai!")
                    st.rerun()
                else:
                    st.warning(f"'{clean_create}' pehle se **{new_field_type}** list mein maujood hai!")

    custom_items = []
    if not df_mast.empty:
        for _, m in df_mast.iterrows():
            f_type = str(m["Field_Type"]).strip()
            c_name = str(m["Custom_Name"]).strip()
            if not f_type or not c_name:
                continue
            usage_cnt = 0
            if not df_rec.empty:
                if f_type == "Project Component":
                    usage_cnt = int((df_rec["Component"].astype(str).str.strip() == c_name).sum())
                elif f_type == "Category / Department":
                    usage_cnt = int((df_rec["Category_Dept"].astype(str).str.strip() == c_name).sum())
                elif f_type == "Action / Status":
                    usage_cnt = int((df_hist["Stage_Title"].astype(str).str.strip() == c_name).sum())
            custom_items.append({
                "Field_Type": f_type,
                "Custom_Name": c_name,
                "Created_By": str(m["Created_By"]).strip() or "Unknown",
                "Created_On": str(m["Created_On"]).strip(),
                "Used_In_Records": usage_cnt
            })

    if not custom_items:
        st.info("Abhi tak koi custom option save nahi hai. Upar 'Create' box se naya option banayein.")
    else:
        df_custom = pd.DataFrame(custom_items)
        st.dataframe(
            df_custom,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Field_Type": "Field Type",
                "Custom_Name": "Custom Saved Name",
                "Created_By": "Created By (User)",
                "Created_On": "Created Date & Time",
                "Used_In_Records": "Total Usage"
            }
        )

        with st.container(border=True):
            st.markdown("##### ✏️ Rename (Edit) ya 🗑️ Delete Karein")

            col_sel1, col_sel2 = st.columns(2)
            sel_type = col_sel1.selectbox("Field Type Chunein:", sorted(df_custom["Field_Type"].unique().tolist()), key="dc_type_sel")
            type_options = df_custom[df_custom["Field_Type"] == sel_type]["Custom_Name"].tolist()
            sel_old_name = col_sel2.selectbox("Kaunsa Custom Naam Rename / Delete Karna Hai?", type_options, key="dc_name_sel")

            item_info = df_custom[(df_custom["Field_Type"] == sel_type) & (df_custom["Custom_Name"] == sel_old_name)].iloc[0]
            st.info(f"👤 Yeh option **{item_info['Created_By']}** dwara **{item_info['Created_On']}** ko banaya gaya tha (Abhi **{item_info['Used_In_Records']}** entries mein use ho raha hai).")

            act_col1, act_col2 = st.columns(2)

            with act_col1:
                st.markdown("**1. Rename / Sudhar Karein**")
                new_renamed_val = st.text_input("Naya Sahi Naam Likhein:", value=sel_old_name, key="dc_rename_input")
                if st.button("✏️ Update / Rename Name", type="primary", use_container_width=True):
                    clean_new = new_renamed_val.strip()
                    if not clean_new:
                        st.error("Naya naam khali nahi ho sakta!")
                    elif clean_new == sel_old_name:
                        st.warning("Koi badlav nahi kiya gaya hai.")
                    else:
                        all_m_rows = master_ws.get_all_values()
                        for r_idx, r_vals in enumerate(all_m_rows[1:], start=2):
                            if len(r_vals) >= 2 and r_vals[0].strip() == sel_type and r_vals[1].strip() == sel_old_name:
                                master_ws.update_cell(r_idx, 2, clean_new)

                        if sel_type == "Project Component":
                            for cell in records_ws.findall(sel_old_name, in_column=2):
                                records_ws.update_cell(cell.row, 2, clean_new)
                        elif sel_type == "Category / Department":
                            for cell in records_ws.findall(sel_old_name, in_column=3):
                                records_ws.update_cell(cell.row, 3, clean_new)
                        elif sel_type == "Action / Status":
                            for cell in records_ws.findall(sel_old_name, in_column=10):
                                records_ws.update_cell(cell.row, 10, clean_new)
                            for cell in history_ws.findall(sel_old_name, in_column=3):
                                history_ws.update_cell(cell.row, 3, clean_new)
                        clear_data_cache()
                        st.success(f"'{sel_old_name}' ko safaltapurvak '{clean_new}' kar diya gaya hai!")
                        st.rerun()

            with act_col2:
                st.markdown("**2. List Se Delete Karein**")
                st.caption("Delete karne par yeh naam dropdown list se hat jayega (aur jahan use hua hai wahan default value set ho jayegi).")
                confirm_del = st.checkbox(f"Haan, mujhe '{sel_old_name}' delete karna hai", key="dc_confirm_chk")
                if st.button("🗑️ Delete Custom Option", use_container_width=True):
                    if not confirm_del:
                        st.warning("Delete karne se pehle upar checkbox par tick karein!")
                    else:
                        all_m_rows = master_ws.get_all_values()
                        for r_idx in range(len(all_m_rows), 1, -1):
                            r_vals = all_m_rows[r_idx - 1]
                            if len(r_vals) >= 2 and r_vals[0].strip() == sel_type and r_vals[1].strip() == sel_old_name:
                                master_ws.delete_rows(r_idx)

                        if sel_type == "Project Component":
                            for cell in records_ws.findall(sel_old_name, in_column=2):
                                records_ws.update_cell(cell.row, 2, "15 MLD STP")
                        elif sel_type == "Category / Department":
                            for cell in records_ws.findall(sel_old_name, in_column=3):
                                records_ws.update_cell(cell.row, 3, "General")
                        elif sel_type == "Action / Status":
                            for cell in records_ws.findall(sel_old_name, in_column=10):
                                records_ws.update_cell(cell.row, 10, "Submitted / Pending")
                            for cell in history_ws.findall(sel_old_name, in_column=3):
                                history_ws.update_cell(cell.row, 3, "Status Updated")
                        clear_data_cache()
                        st.success(f"'{sel_old_name}' ko list se delete kar diya gaya hai!")
                        st.rerun()
