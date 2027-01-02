# Check both price and capacity

Requires this source checkout (unreleased). With a model configured, run from the repository root:

```sh
uv run --locked --all-extras python examples/34_multi_source_eligibility/app.py
```

```sh
curl -X POST http://127.0.0.1:8000/available-delivery -H 'Content-Type: application/json' -d '{"units":5,"max_cents":900}'
```

For five units, the discounted quote includes pickup at 500 cents, van at 600 and express at 900. Express fits the budget but carries only three units. The nearby van carries four; the regional van carries twelve. If the final quote is discounted and the final check is regional, Python passes only pickup and van to the service selector. Selecting van returns `{"service":"van","total_cents":600}`.

For those same final results, a cap of 500 skips the service selection call. At 499 the endpoint returns HTTP 409. Earlier decisions about rates and depots still use the model. This example uses local pricing and capacity tables and places no order.
