"""Demo page. Run from the project root:  streamlit run app.py"""
from datetime import date

import streamlit as st

from src.address import AddressError, find_address
from src.charts import points_chart, price_chart
from src.explain_price import explain_row
from src.flags import FlagsError
from src.normalise import FLAT_TYPES, TOWNS, is_blank, normalise_phone
from src.score import check_listing


def missing_fields(listing):
    """Names of the compulsory fields that are still empty."""
    missing = []
    if is_blank(listing["block"]) or is_blank(listing["street_name"]):
        missing.append("Postal code, or block and street")
    if is_blank(listing["description"]):
        missing.append("Listing description")
    if not listing["flat_type"]:
        missing.append("Flat type")
    if not listing["price"]:                  # catches 0 as well as empty
        missing.append("Monthly rent")
    if not listing["listing_date"]:
        missing.append("Listing date")
    if not listing["source"]:
        missing.append("Where it was posted")
    return missing


st.set_page_config(page_title="HDB rental risk checker")
st.title("HDB rental risk checker")
st.write("Paste a listing for a whole HDB flat to see warning signs and the reasons behind them.")
st.caption("Fields marked * are compulsory. For the address, give a postal code or a block and street.")

# The address is outside the form, so it appears as soon as you press Enter
address = None
postal_code = st.text_input("Postal code *", placeholder="520813")
if postal_code.strip():
    try:
        address = find_address(postal_code)
        st.success(f"Blk {address['block']} {address['street_name']}, {address['town'] or 'town not known'}")
    except AddressError as error:
        st.error(str(error))
if address is None:
    with st.expander("No postal code? Type the address instead"):
        address = {"block": st.text_input("Block *"),
                   "street_name": st.text_input("Street *", placeholder="Tampines Street 81"),
                   "town": st.selectbox("Town (optional)", TOWNS, index=None)}

# Outside the form too, so the CEA question appears as soon as you enter a number
agent_phone = st.text_input("Phone or WhatsApp number that contacted you", placeholder="9123 4567")
phone_matches = ""
if agent_phone.strip():
    clean_phone = normalise_phone(agent_phone)
    if clean_phone is None:
        st.warning("That isn't a Singapore phone number (8 digits starting with 3, 6, 8 or 9).")
    else:
        st.write("Copy the number, then search it in the Public Register on the CEA website (cea.gov.sg):")
        st.code(clean_phone.replace(" ", ""), language=None)
        cea_answers = {"Not checked yet": "", "This agent's own profile": "Yes",
                       "No result, or a different agent": "No"}
        phone_matches = cea_answers[st.radio("What did CEA show?", list(cea_answers))]
        st.caption("CEA doesn't allow apps to search for you. The number stays on this page: "
                   "it isn't saved or sent anywhere.")

with st.form("listing"):
    description = st.text_area("Listing description *", height=150)
    chat_text = st.text_area("Chat messages (optional)", height=80)
    st.caption("Remove names first. Phone numbers, emails, links and NRICs are hidden "
               "automatically before the text is sent to the Claude API.")
    left, right = st.columns(2)
    flat_type = left.selectbox("Flat type *", FLAT_TYPES, index=None)
    price = right.number_input("Monthly rent (S$) *", min_value=0, step=50, value=None)
    listing_date = left.date_input("Listing date *", value=None, max_value=date.today())
    contact_method = right.selectbox("Contact method", ["In-app chat", "Phone call", "WhatsApp",
                                                        "Telegram", "WeChat"], index=None)
    source = left.selectbox("Where was it posted? *", ["PropertyGuru", "99.co", "Facebook", "Carousell", "Other"],
                            index=None)
    agent_reg_no = right.text_input("Agent registration number", placeholder="R012345A")
    submitted = st.form_submit_button("Check listing", type="primary")

if submitted:
    listing = {
        "description": description, "chat_text": chat_text, "flat_type": flat_type, "price": price,
        **address,
        "listing_date": str(listing_date) if listing_date else None,
        "contact_method": contact_method, "agent_reg_no": agent_reg_no,
        "agent_phone_matches": phone_matches, "source": source,
    }
    # Stop here if something is missing, before the paid Claude call
    missing = missing_fields(listing)
    if missing:
        st.error("Please fill in: " + "; ".join(missing) + ".")
        st.stop()

    try:
        with st.spinner("Checking..."):
            report = check_listing(listing)
    except (FlagsError, FileNotFoundError) as error:
        st.error(str(error))
        st.stop()

    boxes = {"High": st.error, "Medium": st.warning, "Low": st.success}
    show = boxes.get(report["level"], st.info)
    show(f"**{report['level']}{' risk' if report['level'] in boxes else ''}**: {report['points']} points, "
         f"{report['known']} of {report['checks']} checks answered")
    st.caption("This is a risk signal, not proof, and it doesn't say that anyone is a scammer. "
               "Low doesn't mean safe: always view the flat and check the owner or agent before paying.")

    if report["reasons"]:
        st.pyplot(points_chart(report))
    for title, status in [("Warning signs", "flag"), ("No problem found", "ok"), ("Couldn't check", "unknown")]:
        items = [r["detail"] for r in report["results"] if r["status"] == status]
        if items:
            st.subheader(title)
            for item in items:
                st.markdown("- " + item.replace("$", "\\$"))

    if report["price"] and report["price"]["row"] is not None:     # only model estimates have SHAP values
        st.subheader("Why this fair price?")
        st.pyplot(price_chart(explain_row(report["price"]["row"])))
        st.caption("SHAP values from the fair-price model. On average the model is off by about S\\$283 a month.")
