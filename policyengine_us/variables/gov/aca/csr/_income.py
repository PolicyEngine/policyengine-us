import numpy as np


def csr_income(tax_unit, period):
    """Return nonnegative household income for the CSR dollar comparisons."""
    magi = np.maximum(tax_unit("aca_magi", period), 0).astype(np.float64)
    simulation = tax_unit.simulation
    # Keep a caller's MAGI as supplied, including sub-cent amounts. Core
    # records later set_input calls separately from construction inputs.
    if "aca_magi" in simulation.input_variables or any(
        ("aca_magi", branch, period) in simulation._user_input_keys
        for branch in simulation._get_visible_branch_names()
    ):
        return magi
    # Adding cent-denominated components in float32 can leave a sub-cent
    # residual (e.g. $39,125.00390625 for $39,125). Recover cents in
    # float64 before comparing. Never round the FPL cutoffs.
    return np.round(magi, 2)
