# 28. Join two bounded inspections

Requires Summonpot 0.18.0 or later. With a configured model, run `uv run summonpot serve examples/28_independent_repeat_stages/app.py` and POST `{"units":10,"local_units":3,"regional_units":14,"unit_price_cents":500}` to `/quote`.

Inventory can run once or twice. Pricing must run at least twice and at most three times. If the agent checks local then regional stock and finishes pricing after base then volume, the quote is `{"can_fulfill":true,"total_cents":4500}`. The bounds constrain starts and successful completions, not which distinct checks the agent picks. The example is not a reservation or a price guarantee.

Summonpot runs each stage to closure before starting the next. They share a request budget and deadline, not previous-result evidence. The required quote operation reads both final validated results and runs once. Neither stage can depend on the other.
