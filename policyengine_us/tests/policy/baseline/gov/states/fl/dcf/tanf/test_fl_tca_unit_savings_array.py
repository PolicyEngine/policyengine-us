"""An array of unit savings set after the situation is every unit's own total."""

from policyengine_us import Simulation


def families(savings):
    """A parent with these bank savings and a child in each home."""
    people, homes = {}, {}
    for i, amount in enumerate(savings):
        people[f"parent{i}"] = {
            "age": {"2026": 30},
            "bank_account_assets": {"2026": amount},
        }
        people[f"child{i}"] = {"age": {"2026": 5}}
        homes[f"home{i}"] = {"members": [f"parent{i}", f"child{i}"]}
    return Simulation(
        situation={
            "people": people,
            "tax_units": homes,
            "spm_units": homes,
            "families": homes,
            "households": {
                name: {**home, "state_code": {"2026": "FL"}}
                for name, home in homes.items()
            },
        }
    )


def test_an_array_of_unit_savings_replaces_the_personal_savings():
    # Rule 65A-1.716: a family may have up to $2,000.
    savings = [1_500, 0, 5_000]
    personal = families(savings)
    eligible = personal.calculate("fl_tca_resources_eligible", "2026-01")
    assert eligible.tolist() == [True, True, False]

    # The totals are at the limit, a cent above it, and zero. Adding the
    # personal savings would give $3,500, $2,000.01 and $5,000.
    reported = families(savings)
    reported.set_input("spm_unit_cash_assets", 2026, [2_000, 2_000.01, 0])
    eligible = reported.calculate("fl_tca_resources_eligible", "2026-01")
    assert eligible.tolist() == [True, False, True]
