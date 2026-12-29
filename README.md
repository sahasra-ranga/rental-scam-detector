# Rental Fair-Price Estimator and Scam Risk Checker (Singapore)

This project estimates a fair monthly rent for an HDB flat, then checks a rental listing for common scam warning signs. It returns a risk level and shows the reason for every point, so the result can be questioned and checked.

**Scope:** whole HDB flats only. Condos and single-room rentals are excluded, because the HDB dataset has no fair-price data for them.

## Contents
- [How it works](#how-it-works)
- [Data sources](#data-sources)
- [Data cleaning](#data-cleaning)
- [Exploratory data analysis](#exploratory-data-analysis)
- [Fair-price model](#fair-price-model)
- [Rental risk checker](#rental-risk-checker)
- [Demo page](#demo-page)
- [Setup and usage](#setup-and-usage)
- [Project structure](#project-structure)
- [Limitations](#limitations)
- [Privacy](#privacy)
- [Future work](#future-work)
- [Citations](#citations)

## How it works

```mermaid
flowchart TD
    A[HDB rental data] --> B[Clean the data]
    B --> C[Train the fair-price model]
    D[Rental listing] --> E[LLM answers fixed questions about the text]
    D --> F[Python runs the checks]
    E --> F
    C --> F
    F --> G[Python adds up the points]
    G --> H[Risk level with reasons]
```

1. A machine learning model learns typical rents from real HDB rentals.
2. A large language model (LLM) reads the listing text and answers fixed questions, with quotes as evidence.
3. Python compares the rent, text, contact method, source and agent details against a set of rules.
4. Python adds up the points and gives a risk level.

The LLM never decides whether a listing is a scam.

## Data sources

| Source | Used for |
|---|---|
| HDB rental approvals (data.gov.sg API) | Exploratory analysis and the fair-price model |
| HDB Existing Building and HDB Property Information (data.gov.sg) | Turning a postal code into a block, street and town |
| CEA Salesperson Information (data.gov.sg) | Checking an agent's registration number |
| A small, hand-collected sample of listings and scam reports | Trying out the risk checker (kept private) |

PropertyGuru was not scraped, because its Terms of Use prohibit bots and data mining.

## Data cleaning

The raw data has 218,650 rental approvals. `src/clean.py` does the following:

- **Fixes types:** dates and rents are converted, and rows missing a date, town, flat type or rent would be dropped. None were.
- **Removes duplicates by record ID only.** Dates are recorded by month, so two rentals that look identical can both be real.
- **Adds time features:** year, month and months since January 2021.
- **Flags outliers without deleting them.** Rents are compared within each town, flat type and year, using the interquartile range (IQR) rule. This flagged 6,653 rows (3.0%), which are left out of model training.

## Exploratory data analysis

**Dataset:** 218,650 HDB rental approvals, Jan 2021 to Nov 2026 (HDB, via data.gov.sg). The full analysis is in `notebooks/01_explore.ipynb`.

### Key findings

| # | Finding | Why it matters for the model |
|---|---------|------------------------------|
| 1 | **27 towns, 6 flat types** (1-room to Executive) | These become the main categorical features |
| 2 | **Rents rose about 50 to 60% from 2021 to mid-2023**, then stayed flat, with a slight rise in 2026 | Time features are needed, and older data must be adjusted or left out |
| 3 | **Location drives price:** Tengah, Bukit Timah and Central Area are the priciest; Yishun, Bukit Batok and Ang Mo Kio are the cheapest | Location is a strong predictor of fair rent |
| 4 | **Flat size has diminishing returns:** 4-room, 5-room and Executive rents are close together, but Executive has the widest spread | Larger flats need wider "normal" ranges before a price is flagged |
| 5 | **Growth was broad-based:** Tampines, Toa Payoh, Sembawang, Choa Chu Kang and Punggol grew the most (about 60%), but almost every town grew more than 50% | The surge was market-wide, not limited to a few towns |
| 6 | **Weak seasonality:** the second half of the year has slightly fewer rentals but slightly higher median rents | Calendar month is a minor feature |
| 7 | **Uneven data volume:** Jurong West, Tampines and Sengkang have the most rentals; Marine Parade, Bukit Timah and Tengah have the fewest | Fair-price estimates are less reliable in towns with little data |

### The 2021 to 2023 rent surge

Likely contributing factors (based on news reports, not tested in this project):

- **Supply delays:** COVID-19 held up construction of new flats, so many households rented while they waited.
- **Returning demand:** foreign workers and expats came back after border restrictions eased, including people who moved from Hong Kong.
- **Pandemic-era stays:** some Malaysian workers stayed in Singapore during the border closures instead of commuting.

### Charts

#### Median rent by town
![Median rent by town](reports/median_rent_by_town.png)

#### Median rent by flat type
![Median rent by flat type](reports/rent_by_flat_type.png)

#### Median rent by town and flat type
![Median rent by town and flat type](reports/newplot.png)

#### Rent over time
![Rent over time](reports/rent_over_time.png)

#### Seasonal trends
![Rent by calendar month](reports/rent_by_calendar_month.png)

#### Rent by town over time
![Rent by town over time](reports/rent_by_town.png)

## Fair-price model

The model is a random forest that predicts monthly rent from the town, street, block, flat type and date.

### Results

Tested on 18,013 rentals from the most recent 6 months (Jun to Nov 2026), which the model did not see during training. The error is the mean absolute error: how far the estimate is from the real rent on average.

| Model | Average error (S$ a month) |
|---|---|
| Baseline: median rent for the town and flat type | 315 |
| Version 1: random forest with town, flat type and time | 315 |
| **Version 2: adds street and block, trained on 24 months** | **283** |

**Version 1** only matched the baseline. This suggested that town alone is too broad to capture location.

**Version 2** added street and block, and used only the latest 24 months of training data. This cut the error by about 10%. The remaining error is likely partly due to details missing from the data, such as floor level, furnishing and condition.

After testing, the model was retrained on the latest 24 months (Dec 2024 to Nov 2026) and saved for the risk checker.

### How streets and blocks are used

There are too many streets and blocks to give each its own column. Target encoding replaces each street and flat type pair with a number based on its average rent, and does the same for each block.

### What the model relies on

SHAP shows how much each feature moves an estimate up or down. Street combined with flat type matters most, changing the estimate by S$333 a month on average.

![What the fair-price model relies on](reports/shap_overall.png)

SHAP can also explain the estimate for a single flat:

![SHAP explanation for one flat](reports/shap_one_flat.png)

### When there is little or no data

| Situation | What happens |
|---|---|
| The block has no recent rentals | The model relies on the street, flat type and town |
| The street has no recent rentals of that flat type, or no street is given | The town's median rent for that flat type is used instead |
| The town has fewer than 10 such rentals since Dec 2024 | No fair price is given |
| The street is not in the HDB data | No fair price is given, as it may be private housing |

The town median was added after testing 2-room flats with their street hidden. The model was off by about S$870 a month, and the town median by about S$260.

### Tested, not used

I tried giving recent rentals more weight, so the model would react faster to local changes such as a new MRT station. I compared six weightings on four earlier 6-month periods, then tested the best one on the latest 6 months. The error barely changed (S$283.0 vs S$283.3), so I kept the simpler model. The data has no amenity opening dates, so the effect of a new station was not tested directly.

## Rental risk checker

I found too few real scam listings to train a reliable scam classifier. Instead, the checker uses visible rules based on warnings from the Singapore Police Force (SPF) and the Council for Estate Agencies (CEA).

### The checks

1. **Price:** compares the rent with the fair price.
2. **Text:** Claude Haiku 5.5 answers fixed questions about the description and chat, such as "does it ask for payment before a viewing?". It must quote the text, and Python rejects any quote that isn't there.
3. **Mismatch:** compares the town, flat type and rent in the text with the listing's own fields.
4. **Agent:** looks up the registration number on the CEA register. The user searches the phone number on CEA's website and enters the result, because the downloadable register has no phone numbers and CEA's terms don't allow automated searches without written permission.
5. **Contact method:** a chat app such as WhatsApp adds no points by itself, because licensed agents and owners use them too.
6. **Source:** Facebook and Carousell add no points by themselves, because genuine owners post there too. PropertyGuru never lowers the score, because agents can be impersonated.

### Points

| Warning sign | Points |
|---|---|
| Agent's phone number doesn't match the CEA register | 4 |
| Rent is 35% or more below the fair price | 3 |
| Asks for payment before a viewing | 3 |
| Avoids an in-person viewing | 3 |
| Agent's registration number is invalid or not on the CEA register | 3 |
| Rent is 20% to less than 35% below the fair price | 2 |
| Text doesn't match the listing's details | 2 |
| Asks for NRIC, Singpass or bank details early | 2 |
| Claims to be an agent but gives no registration number | 2 |
| Pressure to act fast | 1 |
| Chat app, next to a serious sign | 1 |
| Facebook or Carousell, next to a serious sign | 1 |

A serious sign means payment before viewing, an early request for ID or bank details, or a failed agent check.

I set these points by judgement in `src/score.py`. They were not learned from data.

### Risk levels

| Level | Rule |
|---|---|
| High | 6 points or more |
| Medium | 3 to 5 points |
| Low | 0 to 2 points, with at least 5 of the 10 checks answered |
| Not enough information | 0 to 2 points, with fewer than 5 checks answered |

A check that can't be answered is shown as unknown and never treated as safe.

### Example

This listing was made up for testing: a whole 4-room flat on Tampines Street 81 for S$1,800 a month. The owner is overseas, offers no viewing, and wants a deposit today. Contact is through WhatsApp. It scores 11 points, which is High.

![Points for the example listing](reports/example_risk_points.png)

SHAP isn't used for the risk score, because the score is a sum of visible points and not a trained model.

## Demo page

The Streamlit page lets you paste a listing and see the risk level, the reasons, a points chart and an explanation of the fair price.

You can enter a postal code instead of an address. The page looks it up in `data/hdb_postal_codes.csv`, which covers 10,809 residential HDB blocks. `src/build_postal_codes.py` builds this file by joining two HDB datasets. One has postal codes but only a street code, so each code is matched to the street name with the same set of block numbers. Private housing isn't in the list, so it never gets an HDB fair price.

## Setup and usage

These commands are for macOS or Linux. Run them from the project folder.

**1. Install**

```
git clone https://github.com/sahasra-ranga/rental-scam-detector.git
cd rental-scam-detector
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Add an API key**

```
cp .env.example .env
```

Open `.env` and add your Anthropic API key. The LLM is a paid service. Answers are saved, so checking the same text again is free.

**3. Download and clean the HDB data**

```
python -m src.run_pipeline
```

**4. Start the demo page**

```
streamlit run app.py
```

**Other commands**

```
python -m src.model                 # retrain the fair-price model
python -m src.explain_price         # make the SHAP charts
python -m src.score                 # score the example listing, uses the paid API
python -m pytest                    # run the free tests
python -m src.evaluate synthetic    # test the LLM on made-up texts, uses the paid API
python -m src.evaluate listings     # score your own listings, uses the paid API
```

After retraining on newer data, move `MODEL_FIRST_MONTH` forward in `src/config.py`.

## Project structure

```
app.py                      Streamlit demo page
src/
  config.py                 settings, file paths and dataset IDs
  run_pipeline.py           downloads, saves and cleans the HDB data
  fetch.py                  downloads rentals from data.gov.sg
  db.py                     saves rentals to SQLite
  clean.py                  cleans the data and flags outliers
  model.py                  trains and tests the fair-price model
  predict.py                estimates the fair price for one flat
  explain_price.py          explains the model with SHAP
  normalise.py              standardises towns, streets and flat types
  address.py                finds an address from a postal code
  build_postal_codes.py     builds the postal code file
  flags.py                  asks the LLM the fixed questions
  checks.py                 runs the checks
  score.py                  adds the points and sets the risk level
  charts.py                 draws the points and SHAP charts
  evaluate.py               tests the LLM and scores saved listings
data/hdb_postal_codes.csv   postal codes of HDB blocks
models/fair_price.joblib    saved fair-price model
notebooks/01_explore.ipynb  exploratory data analysis
reports/                    charts used in this README
tests/                      automated tests and made-up listings
```

## Limitations

- **No scam detection accuracy is claimed.** There are too few real scam listings to measure one.
- **The 20 test texts are made up.** They only test whether the LLM reads the text correctly.
- **The result is a signal, not proof.** A "Low" result doesn't mean a listing is safe, and a "High" result doesn't prove a scam.
- **The fair price is an estimate.** It is off by about S$283 a month on average, and doesn't know the floor level, furnishing or condition.
- **The model can react slowly to sudden local changes**, because it learns from the last 24 months of rentals.
- **The agent's phone number must be checked by hand.**

## Privacy

Phone numbers, emails, links, NRICs and agent registration numbers are hidden before text is sent to the LLM. Names with a title, such as "Mr Tan", are hidden too. Other names must be removed by hand. Collected listings are not included in this repository.

## Future work

- Show a fair price range instead of a single number.
- Test the checker on more genuine listings to measure false alarms.
- Retrain the model about every 3 months.
- Add distance to the nearest MRT station, including when each station opened.
- Find a way to verify if agent's mobile number matches CEA registry without breaching their privacy rules.

## Citations

Housing & Development Board. (2021). Renting Out of Flats from Jan 2021 (2026) [Dataset]. data.gov.sg. Retrieved December 19, 2026 from https://data.gov.sg/datasets/d_c9f57187485a850908655db0e8cfe651/view

Housing & Development Board. HDB Existing Building [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_16b157c52ed637edd6ba1232e026258d/view

Housing & Development Board. HDB Property Information [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_17f5382f26140b1fdae0ba2ef6239d2f/view

Council for Estate Agencies. CEA Salesperson Information [Dataset]. data.gov.sg. https://data.gov.sg/datasets/d_07c63be0f37e6e59c07a4ddc2fd87fcb/view
