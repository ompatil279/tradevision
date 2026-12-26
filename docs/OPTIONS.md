# Compare local option chains

Open [Options chain](http://127.0.0.1:3000/options) from the dashboard or Market explorer. The page works with the frontend alone. Files are read in the browser and cleared on reload. There is no broker connection, live quote feed or order entry.

## Try the example

Choose **Try demo**, then switch between expiry dates. Change the measure from open interest to volume. The two sides of the strike chart use the same scale. The example is synthetic. Download **Example CSV** for a template.

## Use your own snapshots

Select an authorised UTF-8 CSV of up to 2 MB with up to 5,000 data rows. Use one symbol and observation date, plain unquoted fields and this exact column order. The following example rows are synthetic.

```csv
symbol,as_of,expiry,strike,call_oi,put_oi,call_volume,put_volume
DEMO,2025-01-06,2025-01-30,950,300,920,88,140
DEMO,2025-01-06,2025-01-30,1000,690,730,320,280
```

- Supply dates as YYYY-MM-DD. The expiry must be on or after the observation date.
- Use one row for each expiry and strike. Supply positive strike prices with up to six decimal places.
- Counts must be whole contracts between zero and one trillion inclusive. Remove thousands separators. Missing counts require a corrected file.
- The ratio uses total puts divided by total calls for the displayed expiry and measure. Zero calls produce a dash. Coverage gaps can distort ratios.

## Compare dates

Load the later CSV first and choose **Earlier CSV** below the chart. Use the same provider, underlying, contract units and reporting period. A snapshot must have an earlier date and the same symbol. Choose an expiry present in both files.

The table subtracts earlier values from current values at each matching strike. The totals include only those matched strikes. A strike present on just one date carries a label and contributes nothing to the difference. If no strike matches, totals are unavailable. Interpreting a change requires checking reporting coverage and any contract adjustments separately.
