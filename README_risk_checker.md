## Rental risk checker

Checks a listing for a whole HDB flat and shows **Low, Medium, High** or **Not enough information**, with the reason for every point.

1. **Price:** compares the rent with the fair-price model. If the model has no recent rentals of that flat type on the street, it uses the town's median rent for the flat type instead, as long as there are at least 10 rentals since December 2024.
2. **Text:** an LLM (Claude Haiku 5.5) answers fixed questions about the description and chat, such as "does it ask for payment before a viewing?". It must quote the text, and Python rejects any quote that isn't there. The LLM never decides whether a listing is a scam.
3. **Mismatch:** compares the town, flat type and rent in the text with the listing's own fields.
4. **Contact and agent:** WhatsApp or another chat app adds no points by itself, because licensed agents and owners use them too. It adds 1 point only next to a serious sign, such as payment before viewing or an agent who isn't on the register. The checker also looks up the agent's registration number on the CEA register (data.gov.sg). You search the phone number on CEA's website yourself and enter what it shows, because the downloadable register has no phone numbers and CEA's terms don't allow automated searches without written permission.
5. **Source:** Facebook and Carousell add no points alone, because genuine owners post there too. They add 1 point next to a serious sign. PropertyGuru never lowers the score, because agents can be impersonated.
6. **Score:** adds points that I set by judgement in `src/score.py`. A chart shows which reasons added the most.

SHAP explains the fair-price model. It isn't used for the risk score, which is a sum of visible points and not a trained model.

### Address from a postal code
The demo page turns a postal code into a block, street and town using `data/hdb_postal_codes.csv` (10,809 residential HDB blocks). `src/build_postal_codes.py` builds it by joining two HDB files. One has postal codes but only a street code, so each code is matched to the street name with the same set of block numbers. Private housing isn't in the list, so it never gets an HDB fair price.

### Limits
- There are too few real scam listings to measure a scam detection accuracy, so none is claimed.
- The 20 test texts in `tests/synthetic_listings.csv` are made up. They only test whether the LLM reads the text correctly.
- A "Low" result doesn't mean a listing is safe, and a "High" result isn't proof of a scam.

### Privacy
Phone numbers, emails, links, NRICs and agent numbers are hidden before text is sent to the LLM. Other names must be removed by hand.

### Run it
```
python -m pytest                    # free tests
python -m src.evaluate synthetic    # LLM test, uses the paid API
python -m src.explain_price         # SHAP charts
streamlit run app.py                # demo page
```

### Citation
Housing & Development Board. HDB Existing Building [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_16b157c52ed637edd6ba1232e026258d/view

Housing & Development Board. HDB Property Information [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_17f5382f26140b1fdae0ba2ef6239d2f/view

Council for Estate Agencies. CEA Salesperson Information [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_07c63be0f37e6e59c07a4ddc2fd87fcb/view
