"""Demo page. Run from the project root:  streamlit run app.py"""
from datetime import date

import streamlit as st

from src.address import AddressError, find_address
from src.charts import points_chart, price_chart
from src.explain_price import explain_row
from src.flags import FlagsError
from src.normalise import FLAT_TYPES, TOWNS
from src.score import check_listing

st.set_page_config(page_title="HDB rental risk checker")
st.title("HDB rental risk checker")
st.write("Paste a listing for a whole HDB flat to see warning signs and the reasons behind them.")

# The address is outside the form, so it appears as soon as you press Enter
address = None
postal_code = st.text_input("Postal code", placeholder="520813")
if postal_code.strip():
    try:
        address = find_address(postal_code)
        st.success(f"Blk {address['block']} {address['street_name']}, {address['town'] or 'town not known'}")
    except AddressError as error:
        st.error(str(error))
if address is None:
    with st.expander("No postal code? Type the address instead"):
        address = {"town": st.selectbox("Town", TOWNS, index=None),
                   "block": st.text_input("Block"),
                   "street_name": st.text_input("Street", placeholder="Tampines Street 81")}

with st.form("listing"):
    description = st.text_area("Listing description", height=150)
    chat_text = st.text_area("Chat messages (optional)", height=80)
    st.caption("Remove names first. Phone numbers, emails, links and NRICs are hidden "
               "automatically before the text is sent to the Claude API.")
    left, right = st.columns(2)
    flat_type = left.selectbox("Flat type", FLAT_TYPES, index=None)
    price = right.number_input("Monthly rent (S$)", min_value=0, step=50, value=None)
    listing_date = left.date_input("Listing date", value=date.today())
    contact_method = right.selectbox("Contact method", ["In-app chat", "Phone call", "WhatsApp",
                                                        "Telegram", "WeChat"], index=None)
    agent_reg_no = st.text_input("Agent registration number", placeholder="R012345A")
    phone_matches = st.radio("Does the agent's phone or WhatsApp number match the CEA public register?",
                             ["Not checked", "Yes", "No"], horizontal=True)
    st.caption("[How to check a number with CEA](https://www.cea.gov.sg/consumers/engaging-a-property-agent/"
               "check-if-your-property-agent-is-registered/). Search the number you were contacted from. "
               "A real agent's name and registration number can be copied.")
    submitted = st.form_submit_button("Check listing", type="primary")

if submitted:
    listing = {
        "description": description, "chat_text": chat_text, "flat_type": flat_type, "price": price,
        **address,
        "listing_date": str(listing_date) if listing_date else None,
        "contact_method": contact_method, "agent_reg_no": agent_reg_no,
        "agent_phone_matches": "" if phone_matches == "Not checked" else phone_matches,
    }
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

    if report["price"] and report["price"]["fair"]:
        st.subheader("Why this fair price?")
        st.pyplot(price_chart(explain_row(report["price"]["row"])))
        st.caption("SHAP values from the fair-price model. On average the model is off by about S\\$283 a month.")
