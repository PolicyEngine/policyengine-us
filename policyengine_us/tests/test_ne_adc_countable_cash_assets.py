import numpy as np

from policyengine_us import Simulation


def test_zero_cash_array_overrides_personal_savings():
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {2026: 40}, "bank_account_assets": {2026: 5_000}},
                "child": {"age": {2026: 8}},
            },
            "spm_units": {"unit": {"members": ["parent", "child"]}},
            "households": {
                "home": {"members": ["parent", "child"], "state_code": {2026: "NE"}}
            },
        }
    )
    simulation.set_input("spm_unit_cash_assets", 2026, np.array([0.0]))
    # The unit's $0 balance replaces the parent's $5,000, so January counts $0.
    cash = simulation.calculate("ne_adc_countable_cash_assets", "2026-01")
    assert cash.tolist() == [0]
