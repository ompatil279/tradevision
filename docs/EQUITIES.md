# Indian equity research

Start from the repository root. The bundled archive is opt-in. The import is idempotent.

```sh
git pull --ff-only
python backend/init_env.py
docker compose up -d --build --wait
docker compose exec backend python -m backend.disclosures
```

Open the [stock screener](http://127.0.0.1:3000/screener) and choose stored filings. Select a symbol for its [company page](http://127.0.0.1:3000/fundamental). For example, choose 1 November 2026 and Improving quarterly performance to inspect ICICI Bank. Open Infosys and move the cutoff from 22 to 24 April 2026 to see its FY26 release appear. A company can be added to a named private watchlist using a Settings account. The form signs out after saving. Technical analysis opens the stored market workspace for the listing, with its selected source and date when available. Demo sector links remain isolated.

## Coverage and sources

The initial archive contains 16 manually normalized entries across three NSE listings. It is a limited historical selection. It does not poll exchanges or provide current coverage of all issuers. Links and conservative time bounds travel with each entry. Financial amounts use ₹ crore. Per-share amounts are rupees. Figures in millions are divided by ten. Annual figures are fiscal years, not trailing four quarters.

- [Infosys FY25](https://www.infosys.com/investors/reports-filings/quarterly-results/2024-2025/q4/documents/ifrs-inr-press-release.pdf) and [FY26](https://www.infosys.com/investors/reports-filings/quarterly-results/2025-2026/q4/documents/ifrs-inr-press-release.pdf) provide consolidated INR results, management guidance and reported free cash flow. The [March 2026 ownership filing](https://www.infosys.com/investors/reports-filings/quarterly-results/documents/share-holding/clause35-march31-2026.pdf) uses the SCRR column for promoter percentage and summed B1 and B2 institutions. The pledge declaration is negative. Publication time was unavailable, so this entry uses the December retrieval bound.
- [TCS consolidated FY26 statements](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q4/IND%20AS/Consolidated.pdf) supply reported profit attributable to shareholders, basic EPS and cash flow. [Q4 release](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q4/IND%20AS/Press%20Release%20-%20INR.pdf) supplies March quarter data. The adjusted annual release excludes exceptional items and is excluded from annual profit comparisons.
- [ICICI Bank quarterly disclosure](https://www.sec.gov/Archives/edgar/data/1103838/000095010326015987/dp255170_6k.htm) supplies standalone results, total income, annualised ROA, CAR, NIM and gross and net non-performing customer asset ratios.

For date-only announcements the archive uses the next midnight in India as both publication and availability upper bounds. Comparative periods first imported from a later document enter history only when that document becomes available. Ingestion time remains independent. A correction uses a new availability timestamp. Neither a period end nor an import date is proof of a prior publication.

## Additional imports

Use only data you have permission to process. Place newline-delimited JSON under the ignored imports directory, following [issuer_reports.jsonl](../backend/issuer_reports.jsonl).

```sh
docker compose cp ./imports/companies.jsonl backend:/tmp/companies.jsonl
docker compose exec backend python -m backend.disclosures --file /tmp/companies.jsonl
```

Each row includes exchange (NSE or BSE), symbol, company, sector, industry_type (corporate, bank or nbfc), scope (standalone or consolidated), period_end (ISO date), report, source, url (HTTPS), published_at and available_at (ISO timestamps with offset) and a facts object. Use exchange symbols matching the [price importer](MARKET_DATA.md). All entries in one command commit together. Provide complete replacement snapshots for revised statements. Scope and reporting conventions must be consistent within a series. The preferred view chooses consolidated if a statement exists and otherwise uses standalone. Supply ownership and event rows under the scope where they should appear.

| Report | Fields in facts |
|---|---|
| annual or quarter | revenue, profit attributable to owners, eps, operating_profit, assets, equity attributable to owners, debt, shares in crore, cfo, capex as positive outlay, fcf, dps. Use revenue for lender total income. Additional lender fields are car, nim, gnpa, nnpa, roa, casa, cost_income and loans. |
| ownership | promoter and institutional as percentages of equity. pledged as a percentage of promoter shares. |
| estimate | expected_eps and the quarter end being estimated. Only estimates available strictly before the original result qualify. |
| guidance | guidance as a sourced narrative. Set period_end to event date. |
| rating | agency, previous_rating and rating as text. Set period_end to event date. |

Enter numbers as JSON numbers. Percentages are expressed in percentage points. Omit missing fields. Supply authorized market prices separately and run the [news collector](NEWS.md) for matched articles. Unavailable metrics remain blank. The starter archive includes no price history, analyst estimates or rating changes.

## Calculations and limitations

- Fiscal growth compares the same month twelve months earlier. Quarterly comparisons require exact three- or twelve-month spacing. Growth is unavailable for a nonpositive base. Earnings surprise is 100 × (first EPS − expected EPS) / absolute expected EPS, excluding zero expectations.
- ROE uses profit divided by mean opening and closing equity. ROCE uses operating profit as EBIT proxy divided by mean equity plus debt across consecutive annual periods. Operating margin divides operating profit by revenue. D/E divides debt by equity. FCF uses a reported value when present, otherwise CFO less capex.
- P/E uses fiscal EPS, P/B uses equity divided by outstanding shares, and dividend yield uses annual DPS divided by price. Valuations require positive denominators, a raw close at most five days old, annual data within 550 days and no known intervening split. A missing corporate action feed can leave undetected basis changes.
- Lenders use ROA, NIM, capital adequacy and asset quality. Corporate leverage, FCF, operating margin and ROCE screens do not apply. Bank and NBFC peer groups remain separate. The rules are research heuristics, not regulatory thresholds.
- Peer medians exclude the listing and require matching sector, industry type, reporting scope and fiscal end. Small peer sets are descriptive. Listings on different exchanges are separate records. Check reporting standards and extraordinary items before comparing issuers.
- The UI shows all nine rule definitions. Assessments describe reported periods. Annual screens suppress stale years. Quarterly improvement and institutional accumulation require a period within 185 days. Missing tests do not pass. Institutional change is a percentage-point difference.
- Technical filters use up to 250 daily observations within one year from one non-simulated provider. They require at least 21 bars without unexplained weekday gaps. Configure exchange holidays. Adjusted OHLC is used when the entire window supports it. Momentum is the 20-session return. Breakout distance compares the close with the preceding 20-session high. RSI uses the Stage 5 calculation.
- Stored news requires matched company or symbol tags and both ingestion and availability by cutoff. The API evaluates the eligible universe in memory before pagination. Benchmark broader coverage before deployment. Historical results reflect the imported universe and are subject to survivorship bias.

## Repeatable checks

See [development](DEVELOPMENT.md) for setup. On a fresh disposable stack with only the bundled issuer archive loaded, run `TV_TEST_DB=1 python scripts/equity_check.py` with Playwright and Chromium installed. The check creates an isolated test account and saves a private watchlist. Use a separate empty disposable database for the Python integration suite.
