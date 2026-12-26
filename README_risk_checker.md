## Rental risk checker

Checks a listing for a whole HDB flat and shows **Low, Medium, High** or **Not enough information**, with the reason for every point.

1. **Price:** compares the rent with the fair-price model.
2. **Text:** an LLM (Claude Haiku 5.5) answers fixed questions about the description and chat, such as "does it ask for payment before a viewing?". It must quote the text, and Python rejects any quote that isn't there. The LLM never decides whether a listing is a scam.
3. **Mismatch:** compares the town, flat type and rent in the text with the listing's own fields.
4. **Contact and agent:** looks for a move to a chat app, and looks up the agent's registration number on the CEA register (data.gov.sg). The phone number is compared by hand, because the downloadable register doesn't include phone numbers.
5. **Score:** adds points that I set by judgement in `src/score.py`. A chart shows which reasons added the most.

SHAP explains the fair-price model. It isn't used for the risk score, which is a sum of visible points and not a trained model.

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
Council for Estate Agencies. CEA Salesperson Information [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_07c63be0f37e6e59c07a4ddc2fd87fcb/view
