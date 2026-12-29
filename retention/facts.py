"""Shared language for stored explanations and source-data verification."""
FEATURES = ["apr", "months_left", "tenure", "late", "complaints", "contacts"]


def facts(row):
    return {
        "apr": f"Annual percentage rate of {row.apr:.2f}%",
        "months_left": f"Months left on loan: {row.months_left}",
        "tenure": f"Months with lender: {row.tenure}",
        "late": f"Late payments in 90 days: {row.late}",
        "complaints": f"Complaints in 90 days: {row.complaints}",
        "contacts": f"Contacts in 90 days: {row.contacts}",
    }
