# Install IMMORTAL EDGE on TradingView

These scripts are for chart study and optional human alerts. They do not place orders.

1. Open TradingView in a browser and sign in to your own account.
2. Open a chart for MES, ES, SPY, or another symbol you are studying.
3. Set the chart timezone to America/New_York.
4. Click Pine Editor at the bottom of the screen.
5. Delete the sample text.
6. Open `IMMORTAL_EDGE.pine` on your computer, copy all of it, and paste it into the editor.
7. Click Save, then Add to chart.
8. Repeat with `IMMORTAL_STRATEGY.pine` only if you want to inspect the rejected E07 research rule. Do not treat its backtest as evidence of an edge.

## Manual check you still need to do

TradingView could not be logged into from this research environment. After you add the indicator:

1. Confirm VWAP, opening range, and Initial Balance appear only after those windows complete.
2. Confirm break markers appear on the closed bar, not before.
3. Replay one historical session and check that a marker does not move after later bars print.
4. If you create an alert, use it only as a notification. Do not connect it to a broker or prop-firm order router.

Python reference levels live in `INDICATORS/reference.py`. Parity tests live in `TESTS/test_indicators.py`.
