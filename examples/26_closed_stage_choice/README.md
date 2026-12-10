# 26. Choose a delivery option after inspection

Requires Summonpot 0.17.0 or later. Run `uv run summonpot serve examples/26_closed_stage_choice/app.py` with a configured model. POST `{"units":3,"unit_price_cents":1250,"available_units":4,"maximum_unit_price_cents":1300}` to `/delivery-quote`.

The application projects the final inspection into pickup and, on a passing closing observation, courier. It then calculates the total from the chosen service. Selecting courier after a passing price check gives 4,200 cents. A failing closing observation allows only pickup and needs no extra selector call. This is a demonstration policy, not an order approval or a live fulfillment check.
