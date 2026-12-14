# 27. Choose directly from a closed inspection

Requires Summonpot 0.18.0 or later. With a configured model, run `uv run summonpot serve examples/27_direct_closed_stage_choice/app.py`. POST `{"units":3,"unit_price_cents":1250,"available_units":4,"maximum_unit_price_cents":1300}` to `/direct-delivery-quote`.

Each inspection returns the options it would allow. The quote operation sees only a choice from the closing inspection's `offers` field, even if an earlier inspection allowed another option. With a passing final check the model can select courier for a total of 4,200 cents or pickup for 3,750 cents. If only pickup is allowed, there is no additional model call. This is a demonstration policy, not a carrier quote or fulfillment check.

Unlike [example 26](../26_closed_stage_choice/README.md), the inspection already produces the eligible list, so no separate projection operation is declared.
