# TradeVision AI roadmap

Each stage has an exit check. Stages 1–3, technical analysis and the global intelligence engine are implemented. Stage 6 requires authorised imports for full coverage. Stage 7 provides news ingestion and local analysis. Broader accuracy evaluation and additional provider verification remain open. Stage 4 has working imports with outstanding provider entitlements. Stage 8 adds source-linked event studies with coverage and calibration checks outstanding. Stage 9 implements gold and silver with provider-dependent coverage. Stage 10 adds dated filings and rule-based screening with limited issuer coverage. Other dashboard forecasts remain illustrative.

| Stage | Deliverable and acceptance check |
|---|---|
| 1. Architecture | Bootstrap the monorepo. Demonstrate web → API → PostgreSQL/pgvector and Redis, including failure reporting. |
| 2. Frontend | Build accessible responsive instrument pages, watchlists, Lightweight Charts candles and ECharts comparisons using labeled fixtures. |
| 3. Backend | Version API contracts, add authentication, migrations, pagination and integration tests. |
| 4. Market data | Ingest licensed NSE stocks, NIFTY, BANK NIFTY and global bars. Verify calendars, splits, missing sessions and replay safety. |
| 5. Technical analysis | Validate moving averages, RSI, volatility and volume against reference series with warmup periods. |
| 6. Global intelligence | Align indices, FX, rates and macro releases by actual availability and vintage. Test holiday mismatches. |
| 7. News intelligence | Deduplicate permitted news, identify entities and evaluate sentiment on labeled samples. |
| 8. Geopolitical intelligence | Map sourced events to exposed regions and sectors. Review confidence and contradictory reports. |
| 9. Commodity intelligence | Gold and silver have separate pipelines, native units, INR comparisons and isolated contracts. Future extensions include energy and explicit roll studies. |
| 10. Fundamental analysis | Normalize filings, ratios and revisions. Verify point-in-time queries against original disclosures. |
| 11. Prediction models | Compare naive, linear, XGBoost and LightGBM forecasts per horizon on chronological splits. Evaluate calibration before adding PyTorch. |
| 12. Backtesting | Walk forward with purged overlapping labels, fees, slippage and historical constituents. Report drawdown and benchmark returns. |
| 13. Multi-agent decision engine | Combine evidence under explicit risk limits. Replay conflicts and require abstention on stale inputs. |
| 14. AI assistant | Retrieve dated sources via pgvector. Test citations, uncertainty and refusal of unsupported claims. |
| 15. Portfolio and paper trading | Simulate orders only. Reconcile positions, cash, costs and exposure from an immutable ledger. |
| 16. Model improvement and deployment | Version models and datasets, monitor drift, gate releases and rehearse rollback. |
