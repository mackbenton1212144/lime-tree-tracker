# Bearss Lime Tree Care Tracker

Interactive Streamlit app for tracking care of a 3-foot Bearss lime tree in Santa Clara, California.

## Features

- Log daily watering and notes
- Send email notification when watering is logged
- Log fertilizer events
- Store all care data in SQLite (`lime_tree.db`)
- View a monthly watering calendar
- See care guidance for watering and fertilizing in Santa Clara climate

## Setup

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Set SMTP environment variables (for watering emails):

   ```bash
   export SMTP_HOST="smtp.gmail.com"
   export SMTP_PORT="587"
   export SMTP_USER="your_email@example.com"
   export SMTP_PASSWORD="your_app_password"
   export SMTP_FROM="your_email@example.com"
   ```

4. Run the app:

   ```bash
   streamlit run app.py
   ```

## Notes

- If SMTP variables are not set, watering logs still save to SQLite, and the app will show an email warning.
- `watering_logs` and `fertilizer_logs` are automatically created in `lime_tree.db`.
