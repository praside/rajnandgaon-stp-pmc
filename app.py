import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib.parse
import hashlib

st.set_page_config(page_title="Rajnandgaon STP - PMC Control Room", layout="wide", page_icon="🏗️")

# Indian Standard Time (IST) Helper
def now_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata"))

# Modern SaaS UI Styling
st.markdown("""
<style>
    .stApp { background-color: #f1f5f9; }
    .metric-card {
        background: white; padding: 14px; border-radius: 12px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06); border-left: 5px solid #2563eb;
        text-align: center; margin-bottom: 8px;
    }
    .record-card {
        background: white; padding: 20px; border-radius: 12px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06); margin-bottom: 10px;
        border: 1px solid #e2e8f0;
    }
    .record-card-overdue {
        background: #fff8f8; padding: 20px; border-radius: 12px;
        box-shadow: 0 2px 10px rgba(220,38,38,0.12); margin-bottom: 10px;
        border: 1.5px solid #f87171;
    }
    .record-card-noaction {
        background: #fffbeb; padding: 20px; border-radius: 12px;
        box-shadow: 0 2px 10px rgba(217,119,6,0.12); margin-bottom: 10px;
        border: 1.5px solid #fbbf24;
    }
    .badge-high { background: #fee2e2; color: #b91c1c; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; }
    .badge-med { background: #fef3c7; color: #b45309; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; }
    .badge-low { background: #dcfce7; color: #15803d; padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; }
    .esc-badge { background: #7f1d1d; color: white; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: bold; }
    .noact-badge { background: #d97706; color: white; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# Persistent Login Token Helper
def make_token(pwd):
    return hashlib.sha256(pwd.encode()).hexdigest()[:16]

valid_token = make_token(st.secrets["APP_PASSWORD"])

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "operator_name" not in st.session_state:
    st.session_state.operator_name = ""
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
if "flash_msg" not in st.session_state:
    st.session_state.flash_msg = ""

if not st.session_state.authenticated:
    if st.query_params.get("auth") == valid_token and st.query_params.get("op"):
        st.session_state.authenticated = True
        st.session_state.operator_name = st.query_params.get("op")

# Multi-Operator Login Screen
if not st.session_state.authenticated:
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.title("🏗️ PMC Digital Control Room")
        st.caption("CONSTRUCTION, TESTING, COMMISSIONING OF ALL COMPONENTS OF RAJNANDGAON SEWAGE TREATMENT PLAN (15 YRS O&M)")
        op_name = st.text_input("Operator / Engineer Name (Audit Log ke liye):", placeholder="e.g. Rahul Verma")
        pwd = st.text_input("Team Access Password:", type="password")
        if st.button("Unlock Portal", use_container_width=True, type="primary"):
            if not op_name.strip():
                st.warning("Kripya apna naam dalein!")
            elif pwd == st.secrets["APP_PASSWORD"]:
                st.session_state.authenticated = True
                st.session_state.operator_name = op_name.strip()
                st.query_params["auth"] = valid_token
                st.query_params["op"] = op_name.strip()
                st.rerun()
            else:
                st.error("Galat Password!")
    st.stop()

# Connect Google Sheets
@st.cache_resource
def connect_gsheet():
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    client = gspread.authorize(creds)
    sheet = client.open("Rajnandgaon_STP_Database")
    return sheet.worksheet("Records"), sheet.worksheet("History")

records_ws, history_ws = connect_gsheet()

def load_data():
    rec_cols = ["ID", "Component", "Category_Dept", "Letter_No", "Subject", "Extra_Details", "Issue_Date", "Reminder_Days", "Reminder_Count", "Status", "Priority", "Last_Action_Date", "Drive_Link", "Updated_By"]
    hist_cols = ["Record_ID", "Update_Date", "Stage_Title", "Remarks", "Operator_Name"]
    
    if not records_ws.row_values(1):
        records_ws.append_row(rec_cols)
    if not history_ws.row_values(1):
        history_ws.append_row(hist_cols)

    df_r = pd.DataFrame(records_ws.get_all_records())
    df_h = pd.DataFrame(history_ws.get_all_records())
    
    for c in rec_cols:
        if c not in df_r.columns:
            df_r[c] = ""
    for c in hist_cols:
        if c not in df_h.columns:
            df_h[c] = ""
            
    return df_r, df_h

df_rec, df_hist = load_data()

STATUS_PROGRESS = {
    "Submitted / Pending": 20,
    "Revise / Reminder Letter Sent": 45,
    "Approved / Closed": 100,
    "Rejected": 100
}

BASE_COMPS = ["15 MLD STP", "26 MLD STP", "Both (15 MLD & 26 MLD STP)", "Sewer Network"]
IGNORED_STAGES = {
    "Revise / Reminder Letter Sent",
    "Approved / Closed",
    "Rejected",
    "Submitted / Pending",
    "Letter / Case Initiated",
    "Other"
}

# Top Header with Greeting & Live Ticking IST Clock
h1, h2 = st.columns([5, 1])
with h1:
    st.markdown("## 🏗️ Rajnandgaon Sewage Treatment Plan (15 Yrs O&M)")
    components.html(f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #334155; font-size: 14.5px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: 0; padding: 2px 0;">
        <span>👋 <b>Hello {st.session_state.operator_name} Sir!</b></span>
        <span style="color: #94a3b8;">|</span>
        <span id="live-ist-clock" style="background: #e2e8f0; color: #0f172a; padding: 3px 10px; border-radius: 6px; font-weight: 600; font-size: 13px;">Loading IST time...</span>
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
        document.getElementById('live-ist-clock').innerHTML = '📅 ' + datePart + ' &nbsp;•&nbsp; 🕒 ' + timePart + ' IST';
    }}
    updateISTClock();
    setInterval(updateISTClock, 1000);
    </script>
    """, height=34)
with h2:
    if st.button("🔒 Logout", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.operator_name = ""
        st.query_params.clear()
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
        raw_rem = str(row["Reminder_Days"]).strip()
        rem_days = int(raw_rem) if raw_rem.isdigit() else 5
        rem_cnt = int(row["Reminder_Count"]) if str(row["Reminder_Count"]).isdigit() else 0
        df_rec.at[idx, "Rem_Days_Int"] = rem_days
        df_rec.at[idx, "Rem_Count_Int"] = rem_cnt

        if row["Status"] == "Approved / Closed":
            approved_cnt += 1
            df_rec.at[idx, "Days_Elapsed"] = 0
            df_rec.at[idx, "Is_Overdue"] = False
            df_rec.at[idx, "Is_No_Action"] = False
        elif row["Status"] != "Rejected":
            try:
                ref_raw = str(row["Last_Action_Date"]).strip() if str(row["Last_Action_Date"]).strip() else str(row["Issue_Date"]).strip()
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
                    overdue_list.append(row)
                else:
                    df_rec.at[idx, "Is_Overdue"] = False
            except:
                in_progress_cnt += 1
                df_rec.at[idx, "Days_Elapsed"] = 0
                df_rec.at[idx, "Is_Overdue"] = False
                df_rec.at[idx, "Is_No_Action"] = False
        else:
            df_rec.at[idx, "Days_Elapsed"] = 0
            df_rec.at[idx, "Is_Overdue"] = False
            df_rec.at[idx, "Is_No_Action"] = False

# Top KPI Cards
k1, k2, k3, k4, k5 = st.columns(5)
k1.markdown(f"<div class='metric-card'><h4>📄 Total Cases</h4><h2>{total_cnt}</h2></div>", unsafe_allow_html=True)
k2.markdown(f"<div class='metric-card' style='border-color:#3b82f6;'><h4>⏳ In Progress</h4><h2 style='color:#2563eb;'>{in_progress_cnt}</h2></div>", unsafe_allow_html=True)
k3.markdown(f"<div class='metric-card' style='border-color:#d97706;'><h4>⚠️ No Action (5d+)</h4><h2 style='color:#d97706;'>{no_action_cnt}</h2></div>", unsafe_allow_html=True)
k4.markdown(f"<div class='metric-card' style='border-color:#dc2626;'><h4>🚨 Revise Due</h4><h2 style='color:#dc2626;'>{len(overdue_list)}</h2></div>", unsafe_allow_html=True)
k5.markdown(f"<div class='metric-card' style='border-color:#16a34a;'><h4>✅ Approved</h4><h2 style='color:#16a34a;'>{approved_cnt}</h2></div>", unsafe_allow_html=True)

# Reminder Alert Banner
if overdue_list:
    with st.expander(f"🚨 REMINDER ALERT: {len(overdue_list)} Cases par tay samay mein action nahi hua (Revise Letter bhejein!)", expanded=True):
        for r in overdue_list:
            esc_txt = f"Reminder #{int(r['Rem_Count_Int'])+1} Due"
            st.error(f"**#{r['ID']} [{r['Component']}] {r['Category_Dept']}** — `{r['Letter_No']}` ({r['Subject']}) | **{esc_txt}** • Beete: **{int(r['Days_Elapsed'])}/{int(r['Rem_Days_Int'])} din**")

# Controlled Navigation Bar
TAB_LIST = [
    "📋 Live Tracking & WhatsApp",
    "➕ Add Any Detail / Letter",
    "📨 Update Action / Revise Letter",
    "🛠️ Data Correction"
]

if st.session_state.active_tab not in TAB_LIST:
    st.session_state.active_tab = TAB_LIST[0]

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

st.markdown("---")

if st.session_state.flash_msg:
    st.success(st.session_state.flash_msg)
    st.session_state.flash_msg = ""

# TAB 1: LIVE TRACKING FEED
if st.session_state.active_tab == "📋 Live Tracking & WhatsApp":
    if df_rec.empty:
        st.info("Abhi koi record nahi hai. 'Add Any Detail / Letter' tab se pehla record dalein.")
    else:
        f1, f2, f3 = st.columns([2, 1, 1])
        search_q = f1.text_input("🔍 Search (Road, Railway, Land, Drawing, Letter No):")
        comp_options_filter = ["All"] + sorted([x for x in df_rec["Component"].astype(str).unique().tolist() if x.strip()])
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
            filtered = filtered[filtered.apply(lambda r: search_q.lower() in str(r).lower(), axis=1)]

        for _, row in filtered.iloc[::-1].iterrows():
            prio_cls = "badge-high" if row["Priority"] == "High" else ("badge-med" if row["Priority"] == "Medium" else "badge-low")
            if row["Is_Overdue"]:
                card_cls = "record-card-overdue"
            elif row["Is_No_Action"]:
                card_cls = "record-card-noaction"
            else:
                card_cls = "record-card"

            prog = STATUS_PROGRESS.get(row["Status"], 60 if row["Status"] not in ["Approved / Closed", "Rejected"] else 100)
            rem_cnt = int(row["Rem_Count_Int"])
            rem_d = int(row["Rem_Days_Int"])

            esc_html = f"<span class='esc-badge'>Escalation: Reminder #{rem_cnt} Sent</span> " if rem_cnt > 0 else ""
            noact_html = f"<span class='noact-badge'>⚠️ No Action ({int(row['Days_Elapsed'])}d)</span> " if row["Is_No_Action"] else ""

            if row["Status"] == "Approved / Closed":
                rem_badge = "<span style='color:#16a34a;font-weight:bold;'>✅ Completed / Closed</span>"
            elif row["Status"] == "Rejected":
                rem_badge = "<span style='color:#dc2626;font-weight:bold;'>❌ Rejected</span>"
            elif rem_d == 0:
                rem_badge = f"<span style='color:#64748b;'>🔕 No Reminder Set ({int(row['Days_Elapsed'])} din se koi update nahi)</span>"
            elif row["Is_Overdue"]:
                rem_badge = f"<span style='color:#dc2626;font-weight:bold;'>🚨 REMINDER #{rem_cnt+1} DUE! ({int(row['Days_Elapsed'])}/{rem_d} din — Revise Letter bhejein)</span>"
            else:
                rem_badge = f"<span style='color:#16a34a;'>⏰ Reminder: {rem_d} din ({int(row['Days_Elapsed'])} din beete)</span>"

            st.markdown(f"""
            <div class='{card_cls}'>
                <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;'>
                    <span><b>#{row['ID']}</b> | <span style='color:#1e3a8a;font-weight:bold;'>{row['Component']}</span> • <b>{row['Category_Dept']}</b> • Ref: <code>{row['Letter_No'] or 'N/A'}</code></span>
                    <div>{noact_html}{esc_html}<span class='{prio_cls}'>{row['Priority']}</span></div>
                </div>
                <h4 style='margin:8px 0 4px 0;'>{row['Subject'] or 'General Record'}</h4>
                <div style='font-size:13px; color:#334155; margin-bottom:6px;'><b>Details / Location:</b> {row['Extra_Details'] or 'N/A'}</div>
                <div style='font-size:12px; color:#475569;'>Issued: <b>{row['Issue_Date']}</b> | Last Action: <b>{row['Last_Action_Date']}</b> | Status: <b>{row['Status']}</b> | By: <i>{row['Updated_By']}</i></div>
                <div style='font-size:13px; margin-top:4px;'>{rem_badge}</div>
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
    st.markdown("#### Naya Clearance, Land Issue, Drawing, ya Letter Record Dalein")
    
    saved_comps = [str(x).strip() for x in df_rec["Component"].unique().tolist() if str(x).strip() and str(x).strip() not in BASE_COMPS and str(x).strip() != "Other"] if not df_rec.empty else []
    all_comp_options = BASE_COMPS + saved_comps + ["Other"]

    saved_cats = []
    if not df_rec.empty:
        for x in df_rec["Category_Dept"].unique().tolist():
            val = str(x).strip()
            if val and val != "Other" and val not in saved_cats:
                saved_cats.append(val)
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
            
            records_ws.append_row([new_id, final_comp, final_cat, final_lno, final_subj, extra_det.strip(), d_str_only, int(rem_days), 0, "Submitted / Pending", prio, d_str_with_time, d_link.strip(), st.session_state.operator_name])
            history_ws.append_row([new_id, d_str_with_time, "Letter / Case Initiated", f"{rem_note} {extra_det.strip()}".strip(), st.session_state.operator_name])
            
            st.session_state.flash_msg = f"✅ Record #{new_id} ({final_subj}) successfully save ho gaya!"
            st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
            st.rerun()

# TAB 3: UPDATE ACTION OR SEND REVISE LETTER
elif st.session_state.active_tab == "📨 Update Action / Revise Letter":
    if df_rec.empty:
        st.info("Update karne ke liye koi record nahi hai.")
    else:
        upd_id = st.selectbox("Case / File Chunein:", df_rec["ID"].tolist(),
                              format_func=lambda x: f"#{x} | [{df_rec[df_rec['ID']==x]['Component'].values[0]} - {df_rec[df_rec['ID']==x]['Category_Dept'].values[0]}] {df_rec[df_rec['ID']==x]['Letter_No'].values[0]} — {df_rec[df_rec['ID']==x]['Subject'].values[0]}",
                              key="upd_case_sel")
        sel_curr = df_rec[df_rec["ID"] == upd_id].iloc[0]
        curr_rem_cnt = int(sel_curr["Rem_Count_Int"])
        st.caption(f"Current Status: **{sel_curr['Status']}** | Reminders Sent Till Date: **{curr_rem_cnt}**")

        base_actions = [
            "Revise / Reminder Letter Sent (Action nahi hone par)",
            "Approved / Closed (Kaam Pura Hua)",
            "Rejected"
        ]
        saved_actions = []
        for col_vals in [df_rec["Status"].tolist(), df_hist["Stage_Title"].tolist()]:
            for x in col_vals:
                val = str(x).strip()
                if val and val not in IGNORED_STAGES and not val.startswith("Revise / Reminder Letter Sent") and val not in saved_actions:
                    saved_actions.append(val)

        all_action_options = base_actions + saved_actions + ["Other"]

        c1, c2, c3 = st.columns(3)
        today_date = now_ist().date()
        action_type = c1.selectbox("Kya Action Lena Hai? *", all_action_options, key="upd_action_sel")
        u_date = c2.date_input("Action / Letter Date", value=today_date, max_value=today_date, key="upd_date_sel")

        is_closed = ("Approved / Closed" in action_type) or (action_type == "Rejected")
        if not is_closed:
            default_rem = int(sel_curr["Rem_Days_Int"])
            new_rem_days = c3.number_input("Agla Reminder Kitne Din Baad? (0 = No Reminder)", min_value=0, max_value=90, value=default_rem, step=1, key="upd_rem_days")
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
                elif is_revise:
                    clean_status = "Revise / Reminder Letter Sent"
                elif "Approved" in action_type:
                    clean_status = "Approved / Closed"
                else:
                    clean_status = action_type.split(" (")[0]

                records_ws.update_cell(cell.row, 8, int(new_rem_days))
                records_ws.update_cell(cell.row, 9, int(new_rem_cnt))
                records_ws.update_cell(cell.row, 10, clean_status)
                records_ws.update_cell(cell.row, 12, d_str_with_time)
                records_ws.update_cell(cell.row, 14, st.session_state.operator_name)

                stage_label = f"{clean_status} #{new_rem_cnt} ({rev_letter_no.strip()})" if (is_revise and rev_letter_no.strip()) else (f"{clean_status} #{new_rem_cnt}" if is_revise else clean_status)
                history_ws.append_row([upd_id, d_str_with_time, stage_label, u_rem.strip(), st.session_state.operator_name])
                
                st.session_state.flash_msg = f"✅ Case #{upd_id} ki timeline update ho gayi! ({d_str_with_time})"
                st.session_state.active_tab = "📋 Live Tracking & WhatsApp"
                st.rerun()

# TAB 4: DATA CORRECTION (Manage Custom "Other" Saved Options + Audit Creator)
elif st.session_state.active_tab == "🛠️ Data Correction":
    st.markdown("#### 🛠️ Custom Saved Options Management (Edit / Rename / Delete)")
    st.caption("Yahan aap 'Other' se banaye gaye sabhi custom Component, Category/Department, aur Action/Status ko dekh, rename ya delete kar sakte hain.")

    # Collect all custom options with creator & creation date info
    custom_items = []

    if not df_rec.empty:
        # 1. Custom Project Components
        seen_comps = set()
        for _, r in df_rec.iterrows():
            c_val = str(r["Component"]).strip()
            if c_val and c_val not in BASE_COMPS and c_val != "Other" and c_val not in seen_comps:
                seen_comps.add(c_val)
                # Find creator from History initiation row for this record
                h_init = df_hist[(df_hist["Record_ID"] == r["ID"]) & (df_hist["Stage_Title"] == "Letter / Case Initiated")]
                creator = h_init["Operator_Name"].values[0] if (not h_init.empty and str(h_init["Operator_Name"].values[0]).strip()) else str(r["Updated_By"])
                created_dt = h_init["Update_Date"].values[0] if not h_init.empty else str(r["Issue_Date"])
                usage_cnt = int((df_rec["Component"].astype(str).str.strip() == c_val).sum())
                custom_items.append({
                    "Field_Type": "Project Component",
                    "Custom_Name": c_val,
                    "Created_By": creator or "Unknown",
                    "Created_On": created_dt,
                    "Used_In_Records": usage_cnt
                })

        # 2. Custom Category / Department
        seen_cats = set()
        for _, r in df_rec.iterrows():
            cat_val = str(r["Category_Dept"]).strip()
            if cat_val and cat_val != "Other" and cat_val not in seen_cats:
                seen_cats.add(cat_val)
                h_init = df_hist[(df_hist["Record_ID"] == r["ID"]) & (df_hist["Stage_Title"] == "Letter / Case Initiated")]
                creator = h_init["Operator_Name"].values[0] if (not h_init.empty and str(h_init["Operator_Name"].values[0]).strip()) else str(r["Updated_By"])
                created_dt = h_init["Update_Date"].values[0] if not h_init.empty else str(r["Issue_Date"])
                usage_cnt = int((df_rec["Category_Dept"].astype(str).str.strip() == cat_val).sum())
                custom_items.append({
                    "Field_Type": "Category / Department",
                    "Custom_Name": cat_val,
                    "Created_By": creator or "Unknown",
                    "Created_On": created_dt,
                    "Used_In_Records": usage_cnt
                })

        # 3. Custom Action / Status
        seen_acts = set()
        for _, h in df_hist.iterrows():
            act_val = str(h["Stage_Title"]).strip()
            if act_val and act_val not in IGNORED_STAGES and not act_val.startswith("Revise / Reminder Letter Sent") and act_val not in seen_acts:
                seen_acts.add(act_val)
                creator = str(h["Operator_Name"]).strip() if str(h["Operator_Name"]).strip() else "Unknown"
                created_dt = str(h["Update_Date"]).strip()
                usage_cnt = int((df_hist["Stage_Title"].astype(str).str.strip() == act_val).sum())
                custom_items.append({
                    "Field_Type": "Action / Status",
                    "Custom_Name": act_val,
                    "Created_By": creator,
                    "Created_On": created_dt,
                    "Used_In_Records": usage_cnt
                })

    if not custom_items:
        st.info("Abhi tak 'Other' se koi custom Component, Category/Department, ya Action nahi banaya gaya hai.")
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

        st.markdown("---")
        st.markdown("##### ✏️ Edit (Rename) ya 🗑️ Delete Karein")

        col_sel1, col_sel2 = st.columns(2)
        sel_type = col_sel1.selectbox("Field Type Chunein:", sorted(df_custom["Field_Type"].unique().tolist()), key="dc_type_sel")
        type_options = df_custom[df_custom["Field_Type"] == sel_type]["Custom_Name"].tolist()
        sel_old_name = col_sel2.selectbox("Kaunsa Custom Naam Edit / Delete Karna Hai?", type_options, key="dc_name_sel")

        # Show creator badge for selected item
        item_info = df_custom[(df_custom["Field_Type"] == sel_type) & (df_custom["Custom_Name"] == sel_old_name)].iloc[0]
        st.info(f"👤 Yeh option **{item_info['Created_By']}** dwara **{item_info['Created_On']}** ko banaya gaya tha (Abhi **{item_info['Used_In_Records']}** entries mein use ho raha hai).")

        act_col1, act_col2 = st.columns(2)

        # RENAME SECTION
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
                    st.success(f"'{sel_old_name}' ko safaltapurvak '{clean_new}' kar diya gaya hai!")
                    st.rerun()

        # DELETE SECTION
        with act_col2:
            st.markdown("**2. List Se Delete Karein**")
            st.caption("Delete karne par yeh naam dropdown list se hat jayega (aur jahan use hua hai wahan default value set ho jayegi).")
            confirm_del = st.checkbox(f"Haan, mujhe '{sel_old_name}' delete karna hai", key="dc_confirm_chk")
            if st.button("🗑️ Delete Custom Option", use_container_width=True):
                if not confirm_del:
                    st.warning("Delete karne se pehle upar checkbox par tick karein!")
                else:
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
                    st.success(f"'{sel_old_name}' ko list se delete kar diya gaya hai!")
                    st.rerun()
