import numpy as np
import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize("order", [("first", "second"), ("second", "first")])
def test_full_month_replacement_includes_zero(order):
    people = {
        name: {"age": {"2026": 40}, "child_support_expense": {"2026": 1_200}}
        for name in order
    }
    people["second"]["ut_fep_child_support_paid"] = {"2026-01": 100}
    simulation = Simulation(
        situation={
            "people": people,
            "spm_units": {name: {"members": [name]} for name in order},
            "households": {
                name: {"members": [name], "state_code": {"2026": "UT"}}
                for name in order
            },
        }
    )
    deduction = "ut_fep_child_support_deduction"
    np.testing.assert_allclose(simulation.calculate(deduction, "2026-01"), [100, 100])
    january = np.array([0 if name == "first" else 100 for name in order])
    original = simulation
    if order[0] == "second":
        simulation = original.get_branch("replacement")
    simulation.set_input("ut_fep_child_support_paid", "2026-01", january)
    if simulation is original:
        # Core invalidates dependent calculations automatically only on branches.
        simulation.drop_computed_arrays()
    np.testing.assert_allclose(simulation.calculate(deduction, "2026-01"), january)
    if simulation is not original:
        np.testing.assert_allclose(original.calculate(deduction, "2026-01"), [100, 100])
    # A stated zero leaves the first payer's entire $1,200 for eleven months.
    for month in range(2, 13):
        np.testing.assert_allclose(
            simulation.calculate(deduction, f"2026-{month:02}"),
            (1_200 - january) / 11,
        )
    np.testing.assert_allclose(
        simulation.calculate(deduction, "2026"), [1_200, 1_200], atol=0.001
    )
