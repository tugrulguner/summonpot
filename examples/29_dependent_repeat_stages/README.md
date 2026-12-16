# 29. Check delivery against final stock

Requires Summonpot 0.19.0 or later. With a configured model, run `uv run summonpot serve examples/29_dependent_repeat_stages/app.py` and POST `{"units":10,"local_units":3,"regional_units":8}` to `/shipping-quote`.

If the agent checks local then regional inventory, each delivery check receives 8 available units. A bike can carry 4 and a van can carry 20. Checking bike then van gives `{"service":"van","units":8,"shipping_cents":800}`. The application quotes a partial shipment; it does not reserve inventory. The goal guides the agent, but the bounds do not require distinct checks.

Unlike [example 28](../28_independent_repeat_stages/README.md), the second stage reads a final field from the first. The quote reads only the second stage. Each stage can finish after one successful check or close at two starts. Both share the request budget and deadline.
