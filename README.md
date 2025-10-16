
# Rental Manager (Sri Lanka) — Streamlit + SQLite

A free, self-hosted rental/property management app with **LKR** currency by default.

## Features
- Properties, tenants, leases
- Monthly rent tracking with periods like `YYYY-MM`
- Payments (cash/bank/online), notes
- Maintenance tickets with cost tracking
- Dashboard: occupancy, expected vs paid this month, recent payments
- Export any table to CSV
- Optional simple admin password via Streamlit `secrets`

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud
1. Push this folder to a **GitHub** repo (e.g., `yourname/rental-manager-sri-lanka`).
2. Go to https://streamlit.io/cloud, connect your GitHub, and select the repo.
3. Set **Python version** 3.10+ and **Main file** `app.py`.
4. (Optional) Add a secret for admin auth:
   In Streamlit Cloud → App → Settings → **Secrets**:
   ```
   ADMIN_PASSWORD = "change-this-strong-password"
   ```

## Notes
- Database is a single `data.db` SQLite file created on first run.
- Currency set to **LKR**; edit `CURRENCY` in `app.py` if needed.
- Monthly logic uses the `period` field (e.g., `2025-10`). Record payments with the correct period.
