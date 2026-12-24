# 31. Quote a checkout across three bounded stages

Requires Summonpot 0.21.0 or later. Configure a model and run `uv run summonpot serve examples/31_multiple_repeat_stages/app.py` from the repository root. In another terminal:

```sh
curl -X POST http://127.0.0.1:8000/checkout-quote -H 'Content-Type: application/json' -d '{"units":10,"local":3,"regional":8,"unit_cents":100}'
```

One possible response is `{"units":8,"service":"van","method":"transfer","total_cents":800}`.

1. Inventory checks the local store (3) then the regional warehouse (8). The closing count is 8, not their sum.
2. Delivery checks a bike (4 fit) then a van (8 fit). The application calculates the subtotal once: 8 items at 100 cents each.
3. Both payment options use that same 800-cent subtotal. Card adds 20 cents; transfer adds nothing. If transfer is last, the quote is 800 cents.

The endpoint uses the final validated option, not necessarily the cheapest. Each stage permits one or two starts. The goal suggests an order but does not enforce distinct choices. If the agent stops at the bike after checking the warehouse, the subtotal is based on 4 items instead. The example does not reserve stock, ship items or charge anyone.
