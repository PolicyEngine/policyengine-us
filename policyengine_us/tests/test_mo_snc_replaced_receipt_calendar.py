"""A replacement receipt array answers for everyone, even if its values repeat."""

import numpy as np
import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize("branch", [False, True], ids=["root", "branch"])
def test_replaced_receipt_calendar(branch):
    receipt = "is_receiving_unemployment_compensation"
    months = [f"2026-{month:02}" for month in range(1, 13)]
    resident = {
        "age": {2026: 70},
        "social_security": {2026: 15_000},
        "ssi_countable_resources": {2026: 0},
        "ssi": {month: 0 for month in months},
        "weeks_unemployed": {2026: 8},
        "total_unemployment_compensation": {2026: 600},
        "mo_ssp_living_arrangement": {"2026-09": "RCF_LEVEL_I", "2026-10": "NONE"},
        "mo_snc_facility_base_charge": {"2026-09": 1_350},
        receipt: {"2026-07": True},
    }
    paid = {"2026-07", "2026-09"}
    people = {
        "july": {**resident, "unemployment_compensation_start_month": {2026: 7}},
        "no_start": resident,
        "neighbor": {**resident, receipt: {month: month in paid for month in months}},
    }
    households = {
        name: {"members": [name], "state_code": {2026: "MO"}} for name in people
    }
    root = Simulation(situation={"people": people, "households": households})
    simulation = root.get_branch("replacement") if branch else root
    for month in months:
        simulation.set_input(receipt, month, np.full(3, month in paid))

    # $1,250 + $600 / 2 exceeds September's $1,350 charge in all three homes.
    assert simulation.calculate("mo_ssp", 2026).tolist() == [0, 0, 0]
    if branch:
        # The original estimates count $0 and $50 respectively in September.
        assert root.calculate("mo_ssp", 2026).tolist() == [150, 100, 0]
