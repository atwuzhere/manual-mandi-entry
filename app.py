from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Manual Mandi Price Entry", layout="wide")
st.title("Manual Mandi Price Entry")

DATA_FILE = Path("manual_entries.csv")
COLUMNS = ["Date", "Price", "Mandi Name", "Location", "Grade/Variety"]


def load_entries() -> pd.DataFrame:
    if not DATA_FILE.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(DATA_FILE)
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = None
    return df[COLUMNS]


with st.form("entry_form", clear_on_submit=True):
    entry_date = st.date_input("1. Date", value=date.today())
    price = st.number_input("2. Price", min_value=0.0, step=0.5, format="%.2f")
    mandi_name = st.text_input("3. Mandi Name", placeholder="Enter mandi name")
    location = st.text_input("4. Location", placeholder="Enter city or state")
    grade_variety = st.text_input("5. Grade/Variety", placeholder="Enter grade or variety")

    submitted = st.form_submit_button("Save Entry", use_container_width=True)

if submitted:
    if not mandi_name.strip() or not location.strip() or not grade_variety.strip():
        st.error("Please fill in Mandi Name, Location, and Grade/Variety.")
    elif price <= 0:
        st.error("Please enter a price greater than 0.")
    else:
        current = load_entries()
        new_row = pd.DataFrame(
            [
                {
                    "Date": str(entry_date),
                    "Price": float(price),
                    "Mandi Name": mandi_name.strip(),
                    "Location": location.strip(),
                    "Grade/Variety": grade_variety.strip(),
                }
            ],
            columns=COLUMNS,
        )
        updated = pd.concat([current, new_row], ignore_index=True)
        updated.to_csv(DATA_FILE, index=False)
        st.success("Saved.")

st.subheader("Saved Entries")
entries = load_entries()
if entries.empty:
    st.info("No entries saved yet.")
else:
    st.dataframe(entries, use_container_width=True, hide_index=True)
    if st.button("Clear All"):
        pd.DataFrame(columns=COLUMNS).to_csv(DATA_FILE, index=False)
        st.rerun()
