# Apply a stock buffer between delivery decisions

Requires Summonpot 0.20.0 or later. With a configured model, run `uv run summonpot serve examples/30_repeat_stage_helpers/app.py` and POST `{"units":10,"local_pairs":2,"regional_pairs":4}` to `/eligible-shipping-quote`.

Stock arrives in packs of two. `unpack` converts the counts once, before the agent chooses which locations to check. If it checks local then regional, the closing count is 8 units. `allocate` holds back 2 units for safety stock and caps the remainder at the requested quantity. Both delivery attempts receive 6. If the agent checks bike then van, the response is `{"service":"van","units":6,"shipping_cents":800}`. The example quotes a shipment; it does not change inventory.

Unlike [example 29](../29_dependent_repeat_stages/README.md), delivery reads `FromResult(policy, "eligible")` without an invocation qualifier. Only the inventory and delivery stages repeat. Each may finish after one check or close at two starts. The choices above illustrate one path, not a guaranteed sequence.
