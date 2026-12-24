# TradeVision Copilot

Open [Research chat](http://127.0.0.1:3000/assistant) after the [standard startup](../README.md). Offline mode needs no model server or API key. The separate Demo tab still uses sample data. Copilot reads stored records only. A new installation can legitimately have no evidence.

## Research workflow

- Ask “NIFTY price history” or “Technical analysis of TCS” for eligible NSE closes and indicators. “Compare Reliance, TCS and Infosys” uses annual filings. Check year, scope and freshness before comparing growth.
- Ask “Global markets”, “News headlines”, “Why is silver falling?” or “What happened during similar geopolitical events?” The last query uses the first event in the stored overview unless you specify an event number such as “event #42”. Historical neighbours use the geopolitical service and pgvector. Headlines and observed changes cannot prove causation.
- Ask “What is the prediction for NIFTY tomorrow?”, then “And gold next week?” One day means one trading session. Forecasts come from recorded experiments. A missing run, a failed gate or an expired reference close cannot yield a new prediction. “NIFTY decisions” retrieves Step 13 evidence. “NIFTY backtesting” reads the holdout replay. “Why did yesterday's prediction fail?” checks issuance in the previous Indian calendar day and compares eligible same-source outcomes. Model contributions explain the estimate only.
- For “What are the risks in my portfolio?” use the dedicated sign-in form with an account created in Settings. Copilot reads only that account's persisted paper trades and recorded cash. It excludes short positions, mismatched currencies and missing or older-than-96-hour marks. A 10% single-position stress assumes all else stays fixed. Totals can be partial. Browser demo orders are separate.
- Use New chat to clear context. Unsupported topics may require rephrasing. Specify one research task per question and check the interpreted tool and horizon. The parser recognises a bounded English vocabulary. The options endpoint lists the supported instruments.

## What-if simulator

Select an instrument, factor, signed change and 1, 3, 5 or 21 sessions. The chat also supports “Which Indian sectors may benefit from lower crude prices?” Sector studies require stored sector index closes. Unspecified shocks use the editable defaults below. Unspecified scenario targets default to NIFTY 50 without prior context.

| Control | Default assumption | Historical measurement |
| --- | ---: | --- |
| Crude oil | +20% | Brent percentage change |
| USD/INR | +5% | Percentage change in INR per USD |
| Federal Reserve | −25 bp | Upper target bound change |
| RBI | +25 bp | Repo rate change |
| Global recession | −2 pp | Change in US annualised quarterly real GDP growth, a limited proxy |
| Geopolitical escalation | +10 points | Change in risk index using events with reliability at least 0.6 |
| FII selling | −5,000 crore INR | Signed net flow level |
| Gold demand | +10% | Change in Indian physical demand |

The engine replays factor releases known by each target close. It skips gaps and prices delayed over 12 hours. Rate, GDP and demand studies skip unchanged observations. It pairs each eligible shock with the following close-to-close percentage return, skipping overlapping return windows. Results require at least 20 windows, three distinct factor values and a shock inside the observed range.

For a selected shock x, fit return = intercept + slope × x + residual by ordinary least squares. Add the 10th, 50th and 90th percentiles of historical residuals to the fitted value for pessimistic, base and optimistic cases. Report sample count, range, slope and R² when available. The date is the latest target close in the input series. Results are hypothetical associations. Residuals can depend on regimes and shock size. Non-overlap does not establish independence. These cases have no guaranteed coverage, omit costs and can reflect corporate actions. No scenarios write to forecast history or issue orders.

## Privacy and optional inference

Leave COPILOT_PROVIDER=offline for deterministic retrieval and answer templates. For optional evidence selection set the following backend variables in the ignored .env file and recreate the backend with `docker compose up -d --force-recreate backend`.

| Variable | OpenAI-compatible cloud | Ollama |
| --- | --- | --- |
| COPILOT_PROVIDER | cloud | ollama |
| COPILOT_URL | Full trusted HTTPS chat completions URL supporting JSON responses | http://host.docker.internal:11434/api/chat from Docker Desktop, or http://127.0.0.1:11434/api/chat from a native backend |
| COPILOT_MODEL | Provider model ID | Installed model tag |
| COPILOT_API_KEY | Server-only bearer credential | Leave blank |

Ensure the backend can reach the local model host. On Linux use a private Docker network with service name ollama or a host gateway. Keep secrets out of URLs, screenshots, chat and client environment variables.

When several statements are eligible and no fixed conclusion is required, the optional model sees only the research intent label and evidence type labels. It selects an integer index. The server renders the retrieved statement. Invalid output or connection failure falls back to offline selection. No user text, retrieved values, account data, headlines or conversation transcript goes to inference. Portfolio queries bypass inference entirely. The browser keeps up to 12 turns in memory and requests logout after a private review. Use HTTPS outside localhost and keep request bodies and authorization headers out of logs.

## Step 15 account

Portfolio questions also retrieve the signed-in user's [virtual ledger](PAPER.md) if present. Review each mark timestamp. Step 15 totals use the last processed bar and are shown independently from the older manual records. Copilot has no trading command.
