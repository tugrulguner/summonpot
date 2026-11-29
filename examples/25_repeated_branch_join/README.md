# 25. Independent quote and bounded inspection

Current source only; published v0.16.0 requires repeated stages to be in a linear chain.

The price calculation and inspection stage have no dependency on each other. The final operation reads the subtotal and the inspection's validated final invocation. The agent chooses which declared check to run or when to finish within the bounds. Application code evaluates the check; the last observation is not approval of the whole order. The stage closes before execution advances, even if another operation is ready.

With a configured model, run `uv run summonpot serve examples/25_repeated_branch_join/app.py` and POST to `/quote-inspection` with `{"units":3,"unit_price_cents":1250,"available_units":4,"maximum_unit_price_cents":1200}`. If the selector runs stock then prices, the response is `{"subtotal_cents":3750,"last_check":"prices","last_check_passed":false}`. The example uses submitted facts, not live inventory and not a database. The repository smoke suite verifies that sequence with a scripted selector.
