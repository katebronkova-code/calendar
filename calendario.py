import streamlit as st
from supabase import create_client, Client
import datetime
import calendar
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="Routine & Calendar Organizer",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded"
)

@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_supabase()

# Stile CSS moderno
st.markdown("""
    <style>
    .main { background-color: #f8f9fa; }
    .stButton>button { border-radius: 8px; font-weight: 500; }
    .task-card {
        background-color: white;
        padding: 12px 16px;
        border-radius: 10px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.04);
        margin-bottom: 10px;
        border-left: 5px solid #3498db;
    }
    </style>
""", unsafe_allow_html=True)

# --- GESTIONE LOGIN ---
if "user" not in st.session_state:
    st.session_state["user"] = None

if not st.session_state["user"]:
    st.markdown("<h1 style='text-align: center;'>🔐 Accedi al tuo Organizer</h1>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.button("Accedi", use_container_width=True):
            try:
                res = supabase.auth.sign_in_with_password({"email": email, "password": password})
                st.session_state["user"] = res.user
                st.rerun()
            except Exception as e:
                st.error(f"Errore di accesso: {e}")
    st.stop()

user_id = st.session_state["user"].id

# --- FUNZIONI DI SUPPORTO PER MODIFICA IMPEGNI ---
def render_task_editor(task, categories_dict, key_prefix):
    """Mostra un expander per modificare o eliminare un impegno."""
    with st.expander(f"✏️ Modifica / Elimina: {task['title']}"):
        with st.form(key=f"edit_form_{key_prefix}_{task['id']}"):
            new_title = st.text_input("Titolo", value=task["title"])
            
            cat_names = list(categories_dict.keys())
            current_cat_name = task["categories"]["name"] if task.get("categories") else (cat_names[0] if cat_names else "Nessuna")
            cat_idx = cat_names.index(current_cat_name) if current_cat_name in cat_names else 0
            new_cat = st.selectbox("Categoria", cat_names if cat_names else ["Nessuna"], index=cat_idx)
            
            c1, c2 = st.columns(2)
            start_obj = datetime.datetime.strptime(task["start_time"][:5], "%H:%M").time()
            end_obj = datetime.datetime.strptime(task["end_time"][:5], "%H:%M").time()
            with c1:
                new_start = st.time_input("Ora Inizio", value=start_obj)
            with c2:
                new_end = st.time_input("Ora Fine", value=end_obj)
                
            new_track = st.checkbox("Traccia trend statistico", value=task.get("track_trend", True))
            
            col_save, col_del = st.columns(2)
            with col_save:
                if st.form_submit_button("💾 Salva Modifiche", use_container_width=True):
                    supabase.table("tasks").update({
                        "title": new_title,
                        "category_id": categories_dict.get(new_cat),
                        "start_time": str(new_start),
                        "end_time": str(new_end),
                        "track_trend": new_track
                    }).eq("id", task["id"]).execute()
                    st.success("Impegno aggiornato!")
                    st.rerun()
            with col_del:
                if st.form_submit_button("🗑️ Elimina Impegno", use_container_width=True):
                    supabase.table("tasks").delete().eq("id", task["id"]).execute()
                    st.warning("Impegno eliminato.")
                    st.rerun()

# Carica categorie globalmente per i menu a tendina
cats_data = supabase.table("categories").select("*").eq("user_id", user_id).execute().data
categories_dict = {c["name"]: c["id"] for c in cats_data}

# --- SIDEBAR MENU ---
st.sidebar.title("📌 Menu Principale")
menu = st.sidebar.radio("Navigazione", [
    "📅 Routine di Oggi", 
    "🗓️ Calendario Mensile", 
    "📋 Giornate Tipo", 
    "🎯 Obiettivi", 
    "📊 Statistiche e Trend"
])

st.sidebar.markdown("---")
if st.sidebar.button("🚪 Esci (Logout)"):
    supabase.auth.sign_out()
    st.session_state["user"] = None
    st.rerun()

# ====================================================
# 1. ROUTINE DI OGGI
# ====================================================
if menu == "📅 Routine di Oggi":
    st.title("📅 Routine di Oggi")
    today = datetime.date.today()
    st.subheader(f"Data odierna: {today.strftime('%d/%m/%Y')}")
    
    tasks = supabase.table("tasks").select("*, categories(name, color)").eq("user_id", user_id).eq("task_date", str(today)).order("start_time").execute().data

    st.markdown("### Attività in programma")
    if not tasks:
        st.info("Nessun impegno inserito per oggi. Vai su 'Calendario' o 'Giornate Tipo' per aggiungerne.")
    else:
        for t in tasks:
            cat_color = t["categories"]["color"] if t.get("categories") else "#3498db"
            cat_name = t["categories"]["name"] if t.get("categories") else "Generale"
            
            col1, col2, col3 = st.columns([1.5, 4, 1])
            with col1:
                st.markdown(f"<span style='color: white; background-color: {cat_color}; padding: 3px 8px; border-radius: 5px; font-size: 12px;'>{cat_name}</span>", unsafe_allow_html=True)
                st.caption(f"🕒 {t['start_time'][:5]} - {t['end_time'][:5]}")
            with col2:
                title_style = "text-decoration: line-through; color: gray;" if t["completed"] else "font-weight: bold;"
                st.markdown(f"<span style='{title_style}'>{t['title']}</span>", unsafe_allow_html=True)
                render_task_editor(t, categories_dict, "today")
            with col3:
                new_status = st.checkbox("Fatta", value=t["completed"], key=f"chk_today_{t['id']}")
                if new_status != t["completed"]:
                    supabase.table("tasks").update({"completed": new_status}).eq("id", t["id"]).execute()
                    st.rerun()

    st.markdown("---")
    st.markdown("### 🎯 Obiettivi da verificare")
    goals = supabase.table("goals").select("*").eq("user_id", user_id).execute().data
    
    is_sunday = (today.weekday() == 6)
    is_last_day = (today.month != (today + datetime.timedelta(days=1)).month)

    active_goals = [
        g for g in goals 
        if g["frequency"] == "daily" 
        or (g["frequency"] == "weekly" and is_sunday) 
        or (g["frequency"] == "monthly" and is_last_day)
    ]

    if not active_goals:
        st.caption("Nessun obiettivo in scadenza oggi (i settimanali appaiono la domenica, i mensili l'ultimo giorno del mese).")
    else:
        for g in active_goals:
            log_data = supabase.table("goal_logs").select("*").eq("goal_id", g["id"]).eq("log_date", str(today)).execute().data
            completed = log_data[0]["completed"] if log_data else False
            
            c1, c2 = st.columns([5, 1])
            with c1:
                freq_label = {"daily": "GIORNALIERO", "weekly": "SETTIMANALE", "monthly": "MENSILE"}[g["frequency"]]
                st.write(f"**[{freq_label}]** {g['title']}")
            with c2:
                g_status = st.checkbox("Raggiunto", value=completed, key=f"goal_today_{g['id']}")
                if g_status != completed:
                    if log_data:
                        supabase.table("goal_logs").update({"completed": g_status}).eq("id", log_data[0]["id"]).execute()
                    else:
                        supabase.table("goal_logs").insert({"goal_id": g["id"], "log_date": str(today), "completed": g_status}).execute()
                    st.rerun()

# ====================================================
# 2. CALENDARIO MENSILE
# ====================================================
elif menu == "🗓️ Calendario Mensile":
    st.title("🗓️ Vista Calendario Mensile")
    
    col_y, col_m = st.columns(2)
    with col_y:
        selected_year = st.selectbox("Anno", [2025, 2026, 2027], index=1)
    with col_m:
        selected_month = st.selectbox("Mese", list(range(1, 13)), format_func=lambda x: calendar.month_name[x], index=datetime.date.today().month - 1)

    # Recupera tutti gli impegni del mese per mostrarli in anteprima nelle celle
    first_day_month = datetime.date(selected_year, selected_month, 1)
    last_day_num = calendar.monthrange(selected_year, selected_month)[1]
    last_day_month = datetime.date(selected_year, selected_month, last_day_num)
    
    month_tasks = supabase.table("tasks").select("task_date, title, categories(color)").eq("user_id", user_id).gte("task_date", str(first_day_month - datetime.timedelta(days=7))).lte("task_date", str(last_day_month + datetime.timedelta(days=7))).execute().data
    
    tasks_by_date = {}
    for mt in month_tasks:
        tasks_by_date.setdefault(mt["task_date"], []).append(mt)

    st.markdown("---")
    cal = calendar.Calendar(firstweekday=0)
    month_days = cal.monthdatescalendar(selected_year, selected_month)

    days_header = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
    cols = st.columns(7)
    for i, d_name in enumerate(days_header):
        cols[i].markdown(f"<div style='text-align: center; font-weight: bold;'>{d_name}</div>", unsafe_allow_html=True)

    for week in month_days:
        cols = st.columns(7)
        for i, day in enumerate(week):
            is_current_month = (day.month == selected_month)
            bg_color = "#ffffff" if is_current_month else "#f1f3f5"
            border = "2px solid #3498db" if day == datetime.date.today() else "1px solid #dee2e6"
            
            day_str = str(day)
            day_events = tasks_by_date.get(day_str, [])
            badges_html = "".join([
                f"<div style='background-color: {ev['categories']['color'] if ev.get('categories') else '#3498db'}; color: white; font-size: 10px; padding: 2px 4px; border-radius: 3px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;'>{ev['title']}</div>"
                for ev in day_events[:3]
            ])
            if len(day_events) > 3:
                badges_html += f"<div style='font-size: 10px; color: gray;'>+{len(day_events)-3} altri...</div>"
            
            with cols[i]:
                st.markdown(f"""
                    <div style='background-color: {bg_color}; border: {border}; padding: 6px; border-radius: 6px; min-height: 95px;'>
                        <small style='color: {"#212529" if is_current_month else "#adb5bd"}; font-weight: bold;'>{day.day}</small>
                        {badges_html}
                    </div>
                """, unsafe_allow_html=True)
                if st.button(f"Gestisci {day.strftime('%d/%m')}", key=f"btn_day_{day}", use_container_width=True):
                    st.session_state["selected_date"] = day_str

    # Scheda Dettagliata Giorno Selezionato
    if "selected_date" in st.session_state:
        sel_date = st.session_state["selected_date"]
        st.markdown("---")
        st.subheader(f"📝 Dettaglio Giorno: {sel_date}")
        
        with st.form("add_task_cal_form", clear_on_submit=True):
            st.write("**Aggiungi nuovo impegno** (sovrapposizioni orarie consentite)")
            t_title = st.text_input("Titolo Impegno")
            sel_cat_name = st.selectbox("Categoria", list(categories_dict.keys()) if categories_dict else ["Nessuna"])
            
            c_start, c_end = st.columns(2)
            with c_start:
                t_start = st.time_input("Ora Inizio", value=datetime.time(9, 0))
            with c_end:
                t_end = st.time_input("Ora Fine", value=datetime.time(10, 0))
                
            t_track = st.checkbox("Traccia trend statistico di questo impegno", value=True)
                
            if st.form_submit_button("➕ Aggiungi Impegno") and t_title:
                supabase.table("tasks").insert({
                    "user_id": user_id,
                    "category_id": categories_dict.get(sel_cat_name),
                    "title": t_title,
                    "task_date": sel_date,
                    "start_time": str(t_start),
                    "end_time": str(t_end),
                    "completed": False,
                    "track_trend": t_track
                }).execute()
                st.success("Impegno aggiunto!")
                st.rerun()

        st.markdown("#### Impegni programmati per questa data")
        day_tasks = supabase.table("tasks").select("*, categories(name, color)").eq("user_id", user_id).eq("task_date", sel_date).order("start_time").execute().data
        if not day_tasks:
            st.caption("Nessun impegno in questa data.")
        for dt in day_tasks:
            c1, c2 = st.columns([5, 1])
            with c1:
                st.write(f"🕒 **{dt['start_time'][:5]} - {dt['end_time'][:5]}** | {dt['title']}")
                render_task_editor(dt, categories_dict, "cal")
            with c2:
                chk = st.checkbox("Fatta", value=dt["completed"], key=f"chk_cal_{dt['id']}")
                if chk != dt["completed"]:
                    supabase.table("tasks").update({"completed": chk}).eq("id", dt["id"]).execute()
                    st.rerun()

# ====================================================
# 3. GIORNATE TIPO
# ====================================================
elif menu == "📋 Giornate Tipo":
    st.title("📋 Gestione Giornate Tipo (Template)")
    
    tab1, tab2, tab3 = st.tabs(["1. Categorie e Colori", "2. Crea/Modifica Template", "3. Applica Template"])
    
    with tab1:
        st.subheader("Nuova Categoria")
        with st.form("cat_form", clear_on_submit=True):
            c_name = st.text_input("Nome Categoria (es. Studio, Sport, Lavoro)")
            c_color = st.color_picker("Colore", "#3498db")
            if st.form_submit_button("Salva Categoria") and c_name:
                supabase.table("categories").insert({
                    "user_id": user_id,
                    "name": c_name,
                    "color": c_color
                }).execute()
                st.success("Categoria creata!")
                st.rerun()
                
        st.markdown("### Categorie Esistenti")
        for c in cats_data:
            col_c1, col_c2 = st.columns([4, 1])
            with col_c1:
                st.markdown(f"<span style='color: {c['color']}; font-size: 20px;'>■</span> **{c['name']}**", unsafe_allow_html=True)
            with col_c2:
                if st.button("🗑️ Elimina", key=f"del_cat_{c['id']}"):
                    supabase.table("categories").delete().eq("id", c["id"]).execute()
                    st.rerun()

    with tab2:
        st.subheader("Crea Nuova Giornata Tipo")
        with st.form("template_form", clear_on_submit=True):
            t_name = st.text_input("Nome Giornata Tipo (es. Giornata Universitaria)")
            if st.form_submit_button("Crea Template") and t_name:
                supabase.table("templates").insert({"user_id": user_id, "name": t_name}).execute()
                st.success("Template creato!")
                st.rerun()
                
        templates = supabase.table("templates").select("*").eq("user_id", user_id).execute().data
        if templates:
            st.markdown("---")
            t_options = {t["name"]: t["id"] for t in templates}
            sel_t_name = st.selectbox("Seleziona Template da configurare", list(t_options.keys()))
            sel_t_id = t_options[sel_t_name]
            
            if st.button("🗑️ Elimina intero Template"):
                supabase.table("templates").delete().eq("id", sel_t_id).execute()
                st.rerun()
            
            with st.form("add_item_template", clear_on_submit=True):
                st.write(f"Aggiungi attività a **{sel_t_name}**")
                item_title = st.text_input("Nome Attività")
                item_cat = st.selectbox("Categoria", list(categories_dict.keys()) if categories_dict else ["Nessuna"])
                c_s, c_e = st.columns(2)
                with c_s:
                    item_start = st.time_input("Inizio", value=datetime.time(9, 0))
                with c_e:
                    item_end = st.time_input("Fine", value=datetime.time(10, 0))
                item_track = st.checkbox("Traccia trend statistico per questa attività", value=True)
                
                if st.form_submit_button("➕ Aggiungi al Template") and item_title:
                    supabase.table("template_items").insert({
                        "template_id": sel_t_id,
                        "category_id": categories_dict.get(item_cat),
                        "title": item_title,
                        "start_time": str(item_start),
                        "end_time": str(item_end),
                        "track_trend": item_track
                    }).execute()
                    st.success("Attività aggiunta!")
                    st.rerun()

            # Lista attività nel template con possibilità di modifica/eliminazione
            st.markdown(f"#### Attività presenti in '{sel_t_name}'")
            t_items = supabase.table("template_items").select("*, categories(name)").eq("template_id", sel_t_id).order("start_time").execute().data
            for it in t_items:
                with st.expander(f"🕒 {it['start_time'][:5]} - {it['end_time'][:5]} | {it['title']} (Trend: {'Sì' if it.get('track_trend', True) else 'No'})"):
                    with st.form(f"edit_tpl_item_{it['id']}"):
                        ed_title = st.text_input("Titolo", value=it["title"])
                        ed_start = st.time_input("Inizio", value=datetime.datetime.strptime(it["start_time"][:5], "%H:%M").time())
                        ed_end = st.time_input("Fine", value=datetime.datetime.strptime(it["end_time"][:5], "%H:%M").time())
                        ed_track = st.checkbox("Traccia trend", value=it.get("track_trend", True))
                        c_b1, c_b2 = st.columns(2)
                        with c_b1:
                            if st.form_submit_button("💾 Aggiorna"):
                                supabase.table("template_items").update({
                                    "title": ed_title,
                                    "start_time": str(ed_start),
                                    "end_time": str(ed_end),
                                    "track_trend": ed_track
                                }).eq("id", it["id"]).execute()
                                st.rerun()
                        with c_b2:
                            if st.form_submit_button("🗑️ Rimuovi"):
                                supabase.table("template_items").delete().eq("id", it["id"]).execute()
                                st.rerun()

    with tab3:
        st.subheader("Applica Template al Calendario")
        templates = supabase.table("templates").select("*").eq("user_id", user_id).execute().data
        if templates:
            t_options = {t["name"]: t["id"] for t in templates}
            apply_t_name = st.selectbox("Template da applicare", list(t_options.keys()), key="apply_sel")
            apply_t_id = t_options[apply_t_name]
            
            mode = st.radio("Modalità applicazione", ["A giorni specifici", "A giorni della settimana (Ricorrente)"])
            
            if mode == "A giorni specifici":
                target_dates = st.date_input("Seleziona una o più date (puoi selezionare un intervallo)", value=[datetime.date.today()])
                if st.button("Applica alle date selezionate"):
                    items = supabase.table("template_items").select("*").eq("template_id", apply_t_id).execute().data
                    # Gestisce sia data singola che tupla (inizio, fine)
                    dates_to_apply = []
                    if isinstance(target_dates, tuple) and len(target_dates) == 2:
                        curr = target_dates[0]
                        while curr <= target_dates[1]:
                            dates_to_apply.append(curr)
                            curr += datetime.timedelta(days=1)
                    elif isinstance(target_dates, tuple) and len(target_dates) == 1:
                        dates_to_apply.append(target_dates[0])
                    else:
                        dates_to_apply.append(target_dates)

                    for d_app in dates_to_apply:
                        for it in items:
                            supabase.table("tasks").insert({
                                "user_id": user_id,
                                "category_id": it["category_id"],
                                "title": it["title"],
                                "task_date": str(d_app),
                                "start_time": it["start_time"],
                                "end_time": it["end_time"],
                                "completed": False,
                                "track_trend": it.get("track_trend", True)
                            }).execute()
                    st.success(f"Template applicato a {len(dates_to_apply)} giorn(o/i)!")
            else:
                dow_map = {"Lunedì": 0, "Martedì": 1, "Mercoledì": 2, "Giovedì": 3, "Venerdì": 4, "Sabato": 5, "Domenica": 6}
                selected_dow = st.multiselect("Seleziona i giorni della settimana", list(dow_map.keys()))
                range_weeks = st.slider("Per quante settimane applicare a partire da oggi?", 1, 12, 4)
                
                if st.button("Applica Ricorrenza"):
                    items = supabase.table("template_items").select("*").eq("template_id", apply_t_id).execute().data
                    today = datetime.date.today()
                    count_days = 0
                    
                    for d_offset in range(range_weeks * 7):
                        check_date = today + datetime.timedelta(days=d_offset)
                        if check_date.weekday() in [dow_map[d] for d in selected_dow]:
                            count_days += 1
                            for it in items:
                                supabase.table("tasks").insert({
                                    "user_id": user_id,
                                    "category_id": it["category_id"],
                                    "title": it["title"],
                                    "task_date": str(check_date),
                                    "start_time": it["start_time"],
                                    "end_time": it["end_time"],
                                    "completed": False,
                                    "track_trend": it.get("track_trend", True)
                                }).execute()
                    st.success(f"Template applicato su {count_days} giorni futuri!")

# ====================================================
# 4. OBIETTIVI
# ====================================================
elif menu == "🎯 Obiettivi":
    st.title("🎯 Gestione Obiettivi")
    
    with st.form("goal_form", clear_on_submit=True):
        g_title = st.text_input("Titolo Obiettivo (es. Leggere 30 minuti, Allenamento 3x)")
        g_freq = st.selectbox("Frequenza di verifica", ["daily", "weekly", "monthly"], format_func=lambda x: {"daily": "Giornaliero (ogni giorno)", "weekly": "Settimanale (chiesto la Domenica)", "monthly": "Mensile (chiesto l'ultimo giorno del mese)"}[x])
        g_track = st.checkbox("Traccia trend statistico di questo obiettivo", value=True)
        
        if st.form_submit_button("➕ Crea Obiettivo") and g_title:
            supabase.table("goals").insert({
                "user_id": user_id,
                "title": g_title,
                "frequency": g_freq,
                "track_trend": g_track
            }).execute()
            st.success("Obiettivo creato!")
            st.rerun()
            
    st.markdown("### I tuoi Obiettivi Attivi")
    goals = supabase.table("goals").select("*").eq("user_id", user_id).execute().data
    for g in goals:
        with st.expander(f"🎯 [{g['frequency'].upper()}] {g['title']}"):
            with st.form(f"edit_goal_{g['id']}"):
                ed_g_title = st.text_input("Titolo", value=g["title"])
                freq_keys = ["daily", "weekly", "monthly"]
                ed_g_freq = st.selectbox("Frequenza", freq_keys, index=freq_keys.index(g["frequency"]), format_func=lambda x: {"daily": "Giornaliero", "weekly": "Settimanale", "monthly": "Mensile"}[x])
                ed_g_track = st.checkbox("Traccia trend", value=g["track_trend"])
                c1, c2 = st.columns(2)
                with c1:
                    if st.form_submit_button("💾 Salva"):
                        supabase.table("goals").update({"title": ed_g_title, "frequency": ed_g_freq, "track_trend": ed_g_track}).eq("id", g["id"]).execute()
                        st.rerun()
                with c2:
                    if st.form_submit_button("🗑️ Elimina"):
                        supabase.table("goals").delete().eq("id", g["id"]).execute()
                        st.rerun()

# ====================================================
# 5. STATISTICHE E TREND
# ====================================================
elif menu == "📊 Statistiche e Trend":
    st.title("📊 Statistiche e Trend di Produttività")
    
    time_range = st.selectbox("Periodo di analisi", ["Settimanale (Ultimi 7 giorni)", "Mensile (Ultimi 30 giorni)", "Annuale (Ultimi 365 giorni)"])
    days_back = 7 if "Settimanale" in time_range else (30 if "Mensile" in time_range else 365)
    start_filter_date = str(datetime.date.today() - datetime.timedelta(days=days_back))
    
    # --- SEZIONE 1: ATTIVITÀ ---
    st.subheader("📌 Andamento Attività")
    tasks = supabase.table("tasks").select("title, task_date, completed, track_trend, categories(name, color)").eq("user_id", user_id).gte("task_date", start_filter_date).lte("task_date", str(datetime.date.today())).execute().data
    
    if not tasks:
        st.info("Nessun dato registrato nel periodo selezionato.")
    else:
        df = pd.DataFrame(tasks)
        df_tracked = df[df["track_trend"] == True].copy()
        
        if df_tracked.empty:
            st.warning("Nessuna attività con tracciamento trend attivo nel periodo.")
        else:
            # Metriche percentuali
            tot_tasks = len(df_tracked)
            comp_tasks = len(df_tracked[df_tracked["completed"] == True])
            perc_tasks = round((comp_tasks / tot_tasks) * 100, 1) if tot_tasks > 0 else 0
            
            m1, m2, m3 = st.columns(3)
            m1.metric("Attività Tracciate Programmate", tot_tasks)
            m2.metric("Attività Completate", comp_tasks)
            m3.metric("Tasso di Completamento", f"{perc_tasks}%")
            
            # Filtro per singola attività
            unique_titles = ["Tutte le attività tracciate"] + sorted(df_tracked["title"].unique().tolist())
            selected_activity = st.selectbox("Filtra grafico per specifica attività", unique_titles)
            
            df_plot = df_tracked[df_tracked["completed"] == True].copy()
            if selected_activity != "Tutte le attività tracciate":
                df_plot = df_plot[df_plot["title"] == selected_activity]
                
            if not df_plot.empty:
                df_plot["task_date"] = pd.to_datetime(df_plot["task_date"])
                # Raggruppa per data e titolo
                trend_df = df_plot.groupby(["task_date", "title"]).size().reset_index(name="Completamenti")
                fig = px.bar(trend_df, x="task_date", y="Completamenti", color="title", title=f"Trend Completamenti ({time_range})")
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.caption("Nessun completamento registrato per questa selezione.")

    st.markdown("---")
    
    # --- SEZIONE 2: OBIETTIVI ---
    st.subheader("🎯 Andamento Obiettivi")
    user_goals = supabase.table("goals").select("id, title, track_trend").eq("user_id", user_id).eq("track_trend", True).execute().data
    goal_ids = [g["id"] for g in user_goals]
    
    if goal_ids:
        logs = supabase.table("goal_logs").select("log_date, completed, goals(title)").in_("goal_id", goal_ids).gte("log_date", start_filter_date).execute().data
        if logs:
            df_g = pd.DataFrame(logs)
            df_g["Obiettivo"] = df_g["goals"].apply(lambda x: x["title"] if x else "Obiettivo")
            
            tot_g = len(df_g)
            comp_g = len(df_g[df_g["completed"] == True])
            perc_g = round((comp_g / tot_g) * 100, 1) if tot_g > 0 else 0
            
            gm1, gm2 = st.columns(2)
            gm1.metric("Verifiche Obiettivi nel Periodo", tot_g)
            gm2.metric("Percentuale Successo Obiettivi", f"{perc_g}%")
            
            df_g_comp = df_g[df_g["completed"] == True].copy()
            if not df_g_comp.empty:
                df_g_comp["log_date"] = pd.to_datetime(df_g_comp["log_date"])
                trend_g = df_g_comp.groupby(["log_date", "Obiettivo"]).size().reset_index(name="Raggiunti")
                fig_g = px.bar(trend_g, x="log_date", y="Raggiunti", color="Obiettivo", title=f"Trend Obiettivi Raggiunti ({time_range})")
                st.plotly_chart(fig_g, use_container_width=True)
        else:
            st.caption("Nessuna verifica obiettivo registrata in questo periodo.")