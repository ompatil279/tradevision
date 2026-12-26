# Paper trading and portfolios

## Start

Run from the repository root with Docker Compose.

```sh
python backend/init_env.py
docker compose up -d --build --wait
docker compose ps
```

Open [Paper Trading](http://localhost:3000/paper). Sign in or tick Create a new account. Set starting INR capital (default ₹1,00,000) and choose daily or minute execution. You can connect a feed later. Account capital, execution interval and a connected source are fixed. Use the internal tabs to move between orders, portfolio, journal, risk and alerts while signed in. The token is kept in tab memory. Sign out to revoke the session.

This is a virtual, long-only NSE cash equity simulator. It has no broker order endpoint. Demo, legacy manual records and the Step 15 account are independent. Copilot can retrieve both persisted ledgers for the signed-in owner. Demo clicks never fund, trade or validate a strategy.

## Review and export journal notes

In Paper Trading → Journal, search saved notes by text, symbol or exact order number (such as #12). Combine the search with note type and optional dates. Both dates include the full day in India. The summary counts unique linked orders, so two notes about one order count once toward that figure. Clear filters restores all loaded notes.

Export matching notes (CSV) downloads only the visible results, newest first. Timestamps in the file are UTC. The browser creates the file locally and prefixes potential spreadsheet formulas with an apostrophe. Treat the download as private since it contains your journal text.

Run the journal tests from the repository root with Node 22.18+ using `node --test scripts/journal.test.mjs`.

## Data requirements

Use the [market data guide](MARKET_DATA.md). For example, given permitted daily CSV files in the specified format, run the following commands. Replace the filenames, symbol and source with your own.

```sh
docker compose cp imports/TCS.csv backend:/tmp/TCS.csv
docker compose exec backend python -m backend.ingest csv --file /tmp/TCS.csv --source licensed-eod --symbol TCS --exchange NSE --kind equity --timeframe 1d --mode eod
docker compose cp imports/NIFTY.csv backend:/tmp/NIFTY.csv
docker compose exec backend python -m backend.ingest csv --file /tmp/NIFTY.csv --source licensed-eod --symbol "NIFTY 50" --exchange NSE --kind index --timeframe 1d --mode eod
```

Use simulated mode for synthetic inputs. Simulated sources cannot activate AI. Supply daily closes for sizing even for minute trading. Keep importing later bars with volume using the same source. Minute accounts require 1m bars too. The worker reads the database every 30 seconds. It does not subscribe to a live feed. Check the feed, interval, session, submission time, volume and available history if an order remains open. New orders cannot trade on an old import.

## Order and accounting policy

- The engine observes only bars whose close, publication, availability and ingestion timestamps have passed. Standard daily bars run from 09:15 through 15:30 IST. Minute timestamps mark interval ends. The submitted order must precede the bar start strictly. A completed bar confirms a modeled execution window. The dashboard separates this window from confirmation time. A cursor prevents revised bars from refilling orders.
- Market orders use the next eligible open. Buy limits require the low to reach the limit and use the better of the open and limit. Sell limits and targets use the reverse rule. Sell stops trigger on the low and use the lower of open and stop before adverse slippage. There is no price improvement beyond the recorded range. Marketable orders lacking an eligible modeled price or sufficient volume wait. Full fills share a 1% asset-bar volume ceiling. No partial liquidity fills, live depth or queue simulation.
- A long entry requires a stop below its execution price. Its optional target must be higher. One entry per stock is allowed. A user may reduce a holding in parts. Open sell requests reserve shares. An opening market sale precedes intrabar triggers. The protective stop has priority over an ambiguous target. Targets are deferred on the entry bar. Protective exits cancel conflicting orders. A triggered stop without liquidity can carry to the next market open. Stops may lose more than the planned risk.
- Amounts round to paise. Defaults are modeling assumptions of 10 basis points in aggregate costs per side and 5 basis points in adverse slippage. Edit both under Risk & AI. Limits constrain execution prices. Slippage is embedded in fills and never debited twice. The fee input approximates brokerage and charges. It is not a statutory tax calculator.
- Cost basis includes entry fees. Each sale releases proportional cost basis and realises net proceeds less released basis. Unrealised P&L uses the latest raw mark minus remaining basis. Cash plus marked holdings gives equity. A reconciliation check rebuilds quantities, cash, charges and realised P&L from fills. Database triggers protect finalized orders. Review raw-price discontinuities manually. The simulator does not credit dividends, adjust splits, model settlement or handle short sales.
- Portfolio shows daily observations and the last 30 snapshots in its table. NIFTY 50 is a price benchmark. Both chart series rebase at the first shared observation. Price marks can lag, particularly on daily imports. A missing benchmark stays unavailable.

## Risk and automation

Calculate size uses a limit or latest available close as a preview. At execution the maximum whole shares are the minimum of available cash, remaining sector budget and the risk budget divided by estimated loss per share at the slipped stop, including both fees. Manual orders exceeding capacity are rejected. Automatic entries are sized down. Defaults are 1% of equity per trade and 30% per sector. The latest available filing supplies sector at entry. Unknown stocks share an unclassified bucket.

Require at least 20 prior daily returns, using up to 60. Annual volatility uses sample standard deviation times the square root of 252. Block above 60% by default. Pairwise Pearson correlation on matching date intervals blocks at +0.85 by default. Fewer than 20 shared intervals or undefined correlation blocks another holding. The limits are configurable.

A 3% daily marked loss locks new entries for the rest of the IST day. A 10% decline from peak equity also blocks entries while breached. Both defaults are adjustable. Risk exits remain available under these limits. Emergency suspension cancels pending orders and freezes all execution including stops until resumed. It does not liquidate positions.

AI mode starts disabled. Choose a supported stock and horizon in Risk & AI. The worker requires the matching non-simulated source, a validated [Step 12 archive](BACKTESTING.md) and a fresh bullish or strong bullish [Step 13 setup](DECISIONS.md) for the same version. The entry limit uses the upper entry boundary, the target the lower exit boundary and the stop the supplied protective level. Each snapshot can queue once. The entry window ends at the next session close. Any remaining holding seeks a market exit after the forecast horizon. Validation of the underlying prediction does not demonstrate profitability of this execution policy.

## Alerts and reports

Set MARKET_HOLIDAYS in .env to a JSON object mapping NSE to an array of ISO holiday dates from your approved calendar. Recreate backend and paper after changes. The session helper uses Asia/Kolkata, weekday hours and these exclusions. Without supplied dates it only excludes weekends. Exceptional sessions, early closes and exchange halts require separate review.

| IST window | Worker behavior |
| --- | --- |
| Trading day 08:00 to before 09:15 | One stored-data pre-market briefing |
| 09:15 to before 15:30 | Breaking stories, geopolitical events and new experimental predictions |
| Trading day from 15:45 | One marked performance report |
| Sunday from 08:00 | Weekly market context and covered upcoming releases |

The worker generates one report on its first poll in each window. Missed windows are not backfilled. Use the news and geo profiles for those collectors. Configure price rules under Alerts. Movement is the absolute close-to-close percentage. Support and resistance require crossing the threshold down or up. A breakout exceeds the previous 20 tracked closes. Rules start collecting after creation. Price and trade alerts follow bar availability, including post-close imports. Order, risk and report messages remain private.

Browser notifications require permission and an open signed-in paper tab. Email and Telegram require both account consent and worker configuration in the ignored .env file. Set PAPER_NOTIFY_OWNER to the numeric account id from authenticated GET /api/v1/users/me. This local installation supports one operator-mapped external recipient account. Set PAPER_BOT_TOKEN and PAPER_CHAT_ID for Telegram. For SMTP over TLS on port 465 set PAPER_SMTP_HOST, PAPER_SMTP_USER, PAPER_SMTP_PASSWORD and PAPER_EMAIL_TO. Recreate with `docker compose up -d --force-recreate paper`. Keep credentials server-side. External notices contain the event type only. Delivery attempts are limited to five per poll for recent events and do not automatically retry failures. Review status in Alerts.

## Test hypothetical portfolio changes

Open Portfolio with at least one open paper position. The concentration tiles group holdings by sector or symbol using marked values divided by total equity, including cash. Sector mode highlights weights above the configured sector cap. Select a tile to see its constituents and how much value would be lost if each price moved down to its lower stop.

In **Paper portfolio stress test**, apply a percentage change to one sector or all invested holdings. Expand the affected positions to see each mark, simulated price, position value change and stop status. Cash stays fixed. A position at or below its stop is counted even if it was already below that level before the hypothetical move.

For example, a ₹1,000 paper account with ₹300 in the selected sector loses ₹60 under a 20% decline, leaving ₹940. The calculation assumes constant quantities. It excludes order execution, fees, liquidity and later changes in prices. Reset restores a zero move across all holdings. The control makes no account changes.
