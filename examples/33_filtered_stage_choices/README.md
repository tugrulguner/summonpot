# Filter delivery services by price

Requires this source checkout (unreleased). From the repository root with a configured model:

```sh
uv run --locked --all-extras python examples/33_filtered_stage_choices/app.py
```

```sh
curl -X POST http://127.0.0.1:8000/capped-delivery-estimate -H 'Content-Type: application/json' -d '{"units":5,"max_cents":600}'
```

With the bulk supplier and a final discounted quote, five units cost 500 cents for pickup, 600 by van and 900 by express. `eligible_services` removes express before the agent chooses a service. The next stage checks windows for the selected service. Choosing van and ending on the early window returns `{"service":"van","day":"Wednesday","total_cents":600}`.

For that same quote, a cap of 500 leaves only pickup, so service selection needs no model call. A cap below 500 returns HTTP 409 before checking windows. No order is placed.
