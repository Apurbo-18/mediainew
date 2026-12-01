import json
import sqlite3
from datetime import datetime, date, timedelta, timezone
import streamlit as st

DB = "mediai.db"
BD = timezone(timedelta(hours=6))  # বাংলাদেশ সময়
SLOTS = ["সকাল", "দুপুর", "বিকাল", "রাত"]
ICONS = {"সকাল": "🌅", "দুপুর": "☀️", "বিকাল": "🌤️", "রাত": "🌙"}
# কোন সময় থেকে মনে করানো শুরু হবে (২৪ ঘণ্টার ঘড়িতে)
SLOT_HOUR = {"সকাল": 8, "দুপুর": 14, "বিকাল": 17, "রাত": 21}
UNITS = {"দিন": 1, "সপ্তাহ": 7, "মাস": 30}


def _now():
    return datetime.now(BD)


def _conn():
    return sqlite3.connect(DB)


def init_reminders():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS med_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            doses TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS med_taken (
            med_id INTEGER, slot TEXT, day TEXT,
            PRIMARY KEY (med_id, slot, day))""")
        cols = [r[1] for r in c.execute("PRAGMA table_info(med_list)")]
        if "days" not in cols:
            c.execute("ALTER TABLE med_list ADD COLUMN days INTEGER DEFAULT 30")
        if "start" not in cols:
            c.execute("ALTER TABLE med_list ADD COLUMN start TEXT")
        c.execute("UPDATE med_list SET start=? WHERE start IS NULL",
                  (_now().date().isoformat(),))


@st.fragment(run_every=60)
def _alerts():
    now = _now()
    today = now.date()
    with _conn() as c:
        meds = c.execute(
            "SELECT id, name, doses, days, start FROM med_list").fetchall()
        taken = {(r[0], r[1]) for r in c.execute(
            "SELECT med_id, slot FROM med_taken WHERE day=?",
            (today.isoformat(),))}
    shown = st.session_state.setdefault("med_alerted", set())
    due = []
    for mid, name, doses_json, days, start in meds:
        start_d = date.fromisoformat(start)
        if not (start_d <= today <= start_d + timedelta(days=days - 1)):
            continue
        for slot, dose in json.loads(doses_json).items():
            if now.hour >= SLOT_HOUR[slot] and (mid, slot) not in taken:
                due.append(f"- {ICONS[slot]} {slot}: {name} ({dose})")
                key = (mid, slot, today.isoformat())
                if key not in shown:
                    shown.add(key)
                    st.toast(f"{slot}: {name} - {dose} খাওয়ার সময়", icon="⏰")
    if due:
        st.warning("⏰ এখনো খাওয়া বাকি:\n" + "\n".join(due))


def _progress(mid, doses, days, start_d, taken_all):
    slots = [s for s in SLOTS if s in doses]
    total = days * len(slots)
    done = 0
    for i in range(days):
        day = (start_d + timedelta(days=i)).isoformat()
        for s in slots:
            if (mid, s, day) in taken_all:
                done += 1
    return done, total


def render_reminders():
    init_reminders()
    today_d = _now().date()
    ss = st.session_state
    ss.setdefault("med_add_open", False)
    ss.setdefault("med_open", None)

    _alerts()

    # ---------- নতুন ওষুধ যোগ ----------
    label = "✖ বন্ধ করো" if ss.med_add_open else "➕ নতুন ওষুধ যোগ করো"
    if st.button(label, key="toggle_add", use_container_width=True):
        ss.med_add_open = not ss.med_add_open
        st.rerun()

    if ss.med_add_open:
        with st.form("add_med", clear_on_submit=True):
            name = st.text_input("ওষুধের নাম")
            st.caption("যে সময়ে খাবেন সেখানে ডোজ লেখো, না খেলে খালি রাখো")
            doses = {}
            for s in SLOTS:
                doses[s] = st.text_input(f"{ICONS[s]} {s}", placeholder="যেমন: ২টি")
            st.caption("কতদিন খাবেন?")
            c1, c2 = st.columns(2)
            num = c1.number_input("সংখ্যা", min_value=1, max_value=365, value=7)
            unit = c2.selectbox("একক", list(UNITS.keys()))
            if st.form_submit_button("সেভ করো"):
                chosen = {s: d.strip() for s, d in doses.items() if d.strip()}
                if name.strip() and chosen:
                    total_days = int(num) * UNITS[unit]
                    with _conn() as c:
                        c.execute(
                            "INSERT INTO med_list (name, doses, days, start) "
                            "VALUES (?,?,?,?)",
                            (name.strip(),
                             json.dumps(chosen, ensure_ascii=False),
                             total_days, today_d.isoformat()))
                    ss.med_add_open = False
                    st.rerun()
                else:
                    st.warning("নাম এবং অন্তত একটা সময়ের ডোজ লেখো।")

    st.divider()

    # ---------- সেভ করা ওষুধের তালিকা ----------
    with _conn() as c:
        meds = c.execute(
            "SELECT id, name, doses, days, start FROM med_list ORDER BY id"
        ).fetchall()
        taken_all = {(r[0], r[1], r[2]) for r in c.execute(
            "SELECT med_id, slot, day FROM med_taken")}

    if not meds:
        st.caption("এখনো কোনো ওষুধ যোগ করা হয়নি।")
        return

    st.markdown("**আমার ওষুধ**")
    for n, (mid, name, doses_json, days, start) in enumerate(meds, start=1):
        doses = json.loads(doses_json)
        start_d = date.fromisoformat(start)
        end_d = start_d + timedelta(days=days - 1)
        done, total = _progress(mid, doses, days, start_d, taken_all)
        complete = total > 0 and done == total
        badge = "✅" if complete else f"({done}/{total})"

        is_open = ss.med_open == mid
        arrow = "▾" if is_open else "▸"
        if st.button(f"{arrow} {n}. {name} {badge}", key=f"open{mid}",
                     use_container_width=True):
            ss.med_open = None if is_open else mid
            st.rerun()

        if not is_open:
            continue

        # অগ্রগতি ও অবস্থা
        st.progress(done / total if total else 0.0)
        st.caption(f"{start_d.strftime('%d %b')} থেকে {end_d.strftime('%d %b')} "
                   f"· মোট {days} দিন · {done}/{total} ডোজ সম্পন্ন")
        if complete:
            st.success("✅ কোর্স কমপ্লিট!")
        elif today_d > end_d:
            st.error("⚠️ কোর্সের সময় শেষ, কিছু ডোজ বাকি আছে।")

        if st.button("🗑️ ওষুধটি মুছে ফেলো", key=f"del{mid}"):
            with _conn() as c:
                c.execute("DELETE FROM med_list WHERE id=?", (mid,))
                c.execute("DELETE FROM med_taken WHERE med_id=?", (mid,))
            ss.med_open = None
            st.rerun()

        # দিন ধরে পুরো কোর্সের তালিকা
        slots = [s for s in SLOTS if s in doses]
        for i in range(days):
            d = start_d + timedelta(days=i)
            day_s = d.isoformat()
            mark = "👉 আজ · " if d == today_d else ""
            st.markdown(f"**{mark}দিন {i + 1} · {d.strftime('%d %b')}**")
            cols = st.columns(len(slots))
            for j, s in enumerate(slots):
                was = (mid, s, day_s) in taken_all
                now = cols[j].checkbox(
                    f"{ICONS[s]} {doses[s]}", value=was,
                    key=f"t{mid}_{s}_{i}", disabled=d > today_d)
                if now and not was:
                    with _conn() as c:
                        c.execute("INSERT OR IGNORE INTO med_taken VALUES (?,?,?)",
                                  (mid, s, day_s))
                    st.rerun()
                if not now and was:
                    with _conn() as c:
                        c.execute(
                            "DELETE FROM med_taken WHERE med_id=? AND slot=? AND day=?",
                            (mid, s, day_s))
                    st.rerun()