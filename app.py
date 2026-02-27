import calendar
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime
from email.message import EmailMessage
from typing import Optional

import smtplib
import streamlit as st

DB_PATH = "lime_tree.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS watering_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                watered_on TEXT NOT NULL UNIQUE,
                amount_liters REAL,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fertilizer_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fertilized_on TEXT NOT NULL UNIQUE,
                fertilizer_type TEXT,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()


def save_watering_log(watered_on: date, amount_liters: float, notes: str) -> bool:
    now_iso = datetime.now().isoformat(timespec="seconds")
    with closing(get_connection()) as conn:
        existing = conn.execute(
            "SELECT id FROM watering_logs WHERE watered_on = ?;",
            (watered_on.isoformat(),),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE watering_logs
                SET amount_liters = ?, notes = ?, created_at = ?
                WHERE watered_on = ?;
                """,
                (amount_liters, notes, now_iso, watered_on.isoformat()),
            )
            conn.commit()
            return False

        conn.execute(
            """
            INSERT INTO watering_logs (watered_on, amount_liters, notes, created_at)
            VALUES (?, ?, ?, ?);
            """,
            (watered_on.isoformat(), amount_liters, notes, now_iso),
        )
        conn.commit()
        return True


def save_fertilizer_log(fertilized_on: date, fertilizer_type: str, notes: str) -> bool:
    now_iso = datetime.now().isoformat(timespec="seconds")
    with closing(get_connection()) as conn:
        existing = conn.execute(
            "SELECT id FROM fertilizer_logs WHERE fertilized_on = ?;",
            (fertilized_on.isoformat(),),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE fertilizer_logs
                SET fertilizer_type = ?, notes = ?, created_at = ?
                WHERE fertilized_on = ?;
                """,
                (fertilizer_type, notes, now_iso, fertilized_on.isoformat()),
            )
            conn.commit()
            return False

        conn.execute(
            """
            INSERT INTO fertilizer_logs (fertilized_on, fertilizer_type, notes, created_at)
            VALUES (?, ?, ?, ?);
            """,
            (fertilized_on.isoformat(), fertilizer_type, notes, now_iso),
        )
        conn.commit()
        return True


def get_watering_dates(year: int, month: int) -> set[str]:
    start = date(year, month, 1).isoformat()
    _, days_in_month = calendar.monthrange(year, month)
    end = date(year, month, days_in_month).isoformat()
    with closing(get_connection()) as conn:
        rows = conn.execute(
            """
            SELECT watered_on
            FROM watering_logs
            WHERE watered_on BETWEEN ? AND ?;
            """,
            (start, end),
        ).fetchall()
    return {row["watered_on"] for row in rows}


def get_last_fertilized_date() -> Optional[date]:
    with closing(get_connection()) as conn:
        row = conn.execute(
            """
            SELECT fertilized_on
            FROM fertilizer_logs
            ORDER BY fertilized_on DESC
            LIMIT 1;
            """
        ).fetchone()
    if not row:
        return None
    return datetime.strptime(row["fertilized_on"], "%Y-%m-%d").date()


def get_recent_logs(table_name: str, date_col: str) -> list[sqlite3.Row]:
    query = f"""
        SELECT *
        FROM {table_name}
        ORDER BY {date_col} DESC
        LIMIT 10;
    """
    with closing(get_connection()) as conn:
        rows = conn.execute(query).fetchall()
    return rows


def send_watering_email(
    watered_on: date,
    amount_liters: float,
    notes: str,
    recipient_email: str,
) -> tuple[bool, str]:
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "")

    if not all([smtp_host, smtp_user, smtp_password, smtp_from, recipient_email]):
        return (
            False,
            "Email skipped: set SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, and recipient email.",
        )

    msg = EmailMessage()
    msg["Subject"] = f"Lime Tree Watered - {watered_on.isoformat()}"
    msg["From"] = smtp_from
    msg["To"] = recipient_email
    msg.set_content(
        "\n".join(
            [
                "Your Bearss lime tree watering has been logged.",
                "",
                f"Date: {watered_on.isoformat()}",
                f"Amount: {amount_liters:.1f} L",
                f"Notes: {notes or 'None'}",
                "",
                "Location: Santa Clara, California",
            ]
        )
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return True, f"Email sent to {recipient_email}."
    except Exception as exc:  # noqa: BLE001
        return False, f"Email failed: {exc}"


def render_calendar(year: int, month: int, watered_dates: set[str]) -> str:
    month_name = calendar.month_name[month]
    cal = calendar.monthcalendar(year, month)

    cells = []
    cells.append(
        "<div class='rounded-2xl border border-lime-200 bg-white p-4 shadow-sm'>"
        f"<h3 class='mb-3 text-lg font-semibold text-lime-900'>{month_name} {year}</h3>"
        "<div class='grid grid-cols-7 gap-2 text-center text-sm'>"
    )

    for weekday in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
        cells.append(
            f"<div class='font-semibold text-lime-700 uppercase tracking-wide text-xs'>{weekday}</div>"
        )

    for week in cal:
        for day in week:
            if day == 0:
                cells.append("<div class='rounded-lg bg-slate-50 p-2 text-slate-300'>-</div>")
                continue
            day_iso = date(year, month, day).isoformat()
            if day_iso in watered_dates:
                cells.append(
                    f"<div class='rounded-lg bg-lime-500 p-2 font-semibold text-white'>{day}</div>"
                )
            else:
                cells.append(
                    f"<div class='rounded-lg border border-lime-100 bg-lime-50 p-2 text-lime-800'>{day}</div>"
                )

    cells.append("</div>")
    cells.append(
        "<p class='mt-3 text-xs text-slate-600'>Green days indicate watering was logged.</p></div>"
    )
    return "".join(cells)


def render_care_card(title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="rounded-2xl border border-lime-200 bg-white p-4 shadow-sm">
            <h4 class="text-md font-semibold text-lime-900">{title}</h4>
            <p class="mt-2 text-sm leading-6 text-slate-700">{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Bearss Lime Tree Care Tracker",
        page_icon="🍋",
        layout="wide",
    )
    init_db()

    st.markdown(
        """
        <script src="https://cdn.tailwindcss.com"></script>
        <div class="rounded-2xl bg-gradient-to-r from-lime-600 to-emerald-600 p-6 text-white shadow-lg">
            <h1 class="text-3xl font-bold">Bearss Lime Tree Care Tracker</h1>
            <p class="mt-2 text-sm md:text-base">
                Track watering, fertilizer, and care for your 3-foot Bearss lime tree in Santa Clara, California.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    left, right = st.columns([1, 1])

    with left:
        st.subheader("Log Watering")
        watered_on = st.date_input("Watered on", value=date.today(), key="water_date")
        amount = st.number_input("Amount (liters)", min_value=0.0, max_value=20.0, value=2.0, step=0.1)
        water_notes = st.text_area("Watering notes", placeholder="Example: Soil dry 2 inches down.")

        recipient_email = st.text_input(
            "Notification email",
            placeholder="you@example.com",
            help="You will get an email when watering is logged.",
        )

        if st.button("Save Watering Log", type="primary"):
            is_new_log = save_watering_log(watered_on, amount, water_notes)
            success, message = send_watering_email(watered_on, amount, water_notes, recipient_email.strip())

            if is_new_log:
                st.success(f"Watering logged for {watered_on.isoformat()}.")
            else:
                st.info(f"Updated watering entry for {watered_on.isoformat()}.")

            if success:
                st.success(message)
            else:
                st.warning(message)

    with right:
        st.subheader("Log Fertilizer")
        fertilized_on = st.date_input("Fertilized on", value=date.today(), key="fert_date")
        fert_type = st.selectbox(
            "Fertilizer type",
            [
                "Citrus fertilizer (balanced)",
                "Slow-release citrus blend",
                "Fish emulsion",
                "Compost top-dress",
            ],
        )
        fert_notes = st.text_area("Fertilizer notes", placeholder="Example: Half-strength due to young tree.")

        if st.button("Save Fertilizer Log"):
            is_new_log = save_fertilizer_log(fertilized_on, fert_type, fert_notes)
            if is_new_log:
                st.success(f"Fertilizer logged for {fertilized_on.isoformat()}.")
            else:
                st.info(f"Updated fertilizer entry for {fertilized_on.isoformat()}.")

    st.write("")
    cal_col, schedule_col = st.columns([1.2, 0.8])

    with cal_col:
        st.subheader("Watering Calendar")
        cal_nav_col1, cal_nav_col2 = st.columns(2)
        with cal_nav_col1:
            selected_year = st.selectbox("Year", options=list(range(date.today().year - 1, date.today().year + 3)))
        with cal_nav_col2:
            selected_month = st.selectbox("Month", options=list(range(1, 13)), format_func=lambda m: calendar.month_name[m])

        watered_dates = get_watering_dates(selected_year, selected_month)
        calendar_html = render_calendar(selected_year, selected_month, watered_dates)
        st.markdown(calendar_html, unsafe_allow_html=True)

    with schedule_col:
        st.subheader("Care Guidance")
        today = date.today()
        last_fertilized = get_last_fertilized_date()
        if last_fertilized:
            days_since = (today - last_fertilized).days
            if days_since >= 90:
                fert_msg = "Fertilizer is due now (about every 3 months in warm season)."
            else:
                fert_msg = f"Next fertilizer window in about {90 - days_since} days."
        else:
            fert_msg = "No fertilizer logged yet. Start in spring with light citrus fertilizer."

        render_care_card(
            "Watering (Santa Clara climate)",
            (
                "Check soil moisture daily. Water deeply when the top 2 inches are dry. "
                "For a 3-foot tree, this is often every 2-4 days in summer and 5-10 days in cooler months. "
                "Avoid standing water in the root zone."
            ),
        )
        render_care_card(
            "Fertilizing",
            (
                "Use a citrus-specific fertilizer from March through September. "
                "Apply smaller doses every 6-8 weeks or follow label instructions for slow-release products. "
                f"{fert_msg}"
            ),
        )
        render_care_card(
            "Sun and protection",
            (
                "Bearss lime trees need 8+ hours of sun. Protect from frost when nights drop below 35F "
                "using frost cloth and by reducing watering before cold snaps."
            ),
        )

    st.write("")
    history_col1, history_col2 = st.columns(2)
    with history_col1:
        st.subheader("Recent Watering")
        water_rows = get_recent_logs("watering_logs", "watered_on")
        if water_rows:
            st.dataframe(water_rows, use_container_width=True)
        else:
            st.caption("No watering logs yet.")

    with history_col2:
        st.subheader("Recent Fertilizer")
        fert_rows = get_recent_logs("fertilizer_logs", "fertilized_on")
        if fert_rows:
            st.dataframe(fert_rows, use_container_width=True)
        else:
            st.caption("No fertilizer logs yet.")


if __name__ == "__main__":
    main()
