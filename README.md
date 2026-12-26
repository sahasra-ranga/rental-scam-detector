# Rental Fair-Price Estimator + Scam Detector (Singapore)
Estimates fair HDB rents and flags listings that look like scams.

**Scope:** This project covers whole HDB flats only. Condos and single-room rentals are excluded, because the HDB dataset has no fair-price data for them.

## Data sources
- HDB rental approvals via the data.gov.sg API (dataset d_c9f57187485a850908655db0e8cfe651).
- A small, hand-collected sample of listings and scam reports for labelling (kept private).
- PropertyGuru was not scraped: its Terms of Use prohibit bots and data mining.

## Citation
Housing & Development Board. (2021). Renting Out of Flats from Jan 2021 (2026) [Dataset]. data.gov.sg. Retrieved December 19, 2026 from https://data.gov.sg/datasets/d_c9f57187485a850908655db0e8cfe651/view

## 📊 Exploratory Data Analysis

**Dataset:** 218,650 HDB rental approvals, Jan 2021 – 2026 (HDB, via data.gov.sg)

### Key findings

| # | Finding | Why it matters for the model |
|---|---------|------------------------------|
| 1 | **27 towns, 6 flat types** (1-room to Executive) | These become the main categorical features |
| 2 | **Rents rose ~50–60% from 2021 to mid-2023**, then stayed flat, with a slight rise in 2026 | Time features are needed, and older data must be adjusted or weighted |
| 3 | **Location drives price:** Tengah, Bukit Timah and Central Area are the priciest; Yishun, Bukit Batok and Ang Mo Kio are the cheapest | Town is a strong predictor of fair rent |
| 4 | **Flat size has diminishing returns:** 4-room ≈ 5-room ≈ Executive, but Executive has the widest spread | Larger flats need wider "normal" ranges before a price is flagged |
| 5 | **Growth was broad-based:** Tampines, Toa Payoh, Sembawang, Choa Chu Kang and Punggol grew the most (~60%), but almost every town grew more than 50% | The surge was market-wide, not limited to a few towns |
| 6 | **Weak seasonality:** H2 has slightly fewer rentals but slightly higher median rents | Calendar month is a minor feature |
| 7 | **Uneven data volume:** Jurong West, Tampines and Sengkang have the most rentals; Marine Parade, Bukit Timah and Tengah have the fewest | Fair-price estimates are less reliable in towns with little data |

### The 2021–2023 rent surge
Likely contributing factors (based on news reports, not tested in this project):
- **Supply delays:** COVID-19 held up construction of new flats, so many households rented while they waited.
- **Returning demand:** foreign workers and expats came back after border restrictions eased, including people who moved from Hong Kong.
- **Pandemic-era stays:** some Malaysian workers stayed in Singapore during the border closures instead of commuting.

## Fair-price model

**Version 1:** A random forest using town, flat type and time predicted rents with an average error of S$315 a month, the same as a simple median baseline. This suggested that town alone is too broad to capture location, so Version 2 adds street and block.

*Tested on 18,013 rentals from the most recent 6 months (Jun–Nov 2026), which the model did not see during training.*

**Version 2:** Adding street and block, and training only on the latest 24 months, cut the average error to S$283 a month, about 10% better than the baseline. The remaining error is likely partly due to details missing from the data, such as floor level, furnishing and condition.


### Charts
#### Median Rent by Town
![Median Rent by Town](reports/median_rent_by_town.png)
![Median Rent by Flat Type](reports/rent_by_flat_type.png)
![Median Rent by Town and Flat Type](reports/newplot.png)
![Rent over time](reports/rent_over_time.png)
![Seasonal Trends](reports/rent_by_calendar_month.png)
![Rent by town over time](reports/rent_by_town.png)
