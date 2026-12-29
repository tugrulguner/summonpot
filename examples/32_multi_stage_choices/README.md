# Select a supplier and a delivery service

Requires Summonpot 0.22.0 or later. From the repository root with a configured model:

```sh
uv run --locked --all-extras python examples/32_multi_stage_choices/app.py
```

```sh
curl -X POST http://127.0.0.1:8000/delivery-estimate -H 'Content-Type: application/json' -d '{"units":5}'
```

The catalog offers bulk pricing for five units or more. Below five, the single supplier is bound without asking the model. The first bounded stage tries rates. Only its final validated `services` list supplies the next choice. The second stage checks delivery windows. Neither stage can start more than twice.

With bulk, standard then discount, van, and late then early, the estimate is `{"service":"van","day":"Wednesday","total_cents":600}`. Other permitted choices can produce different estimates. No order is placed.
