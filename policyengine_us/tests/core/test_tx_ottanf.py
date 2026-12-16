"""Household tests for One-Time TANF offer reforms and branch inputs."""

from policyengine_core.reforms import Reform

from policyengine_us import Simulation


class NeutralizeOneTimeTanf(Reform):
    def apply(self):
        self.neutralize_variable("tx_ottanf")


def texas_household(**tanf_inputs):
    return {
        "people": {"parent": {"age": 35}},
        "spm_units": {
            "family": {
                "members": ["parent"],
                "tx_regular_tanf": {"2026-11": 80, "2026-12": 90},
                "takes_up_tanf_if_eligible": True,
                **tanf_inputs,
            }
        },
        "households": {"home": {"members": ["parent"], "state_code": "TX"}},
    }


def test_structural_reform_neutralizes_the_offer():
    sim = Simulation(
        situation=texas_household(tx_ottanf_eligible={"2026-11": True}),
        default_input_period=2026,
        reform=NeutralizeOneTimeTanf,
    )

    assert sim.calculate("tx_ottanf", "2026-11").item() == 0
    assert sim.calculate("tx_ottanf_grant_month", 2026).item() == 0
    assert sim.calculate("tanf", 2026).item() == 80 + 90


def test_a_new_offer_updates_the_branch_election():
    sim = Simulation(situation=texas_household(), default_input_period=2026)
    branch = sim.get_branch("offer_added")
    assert branch.calculate("tx_ottanf_grant_month", 2026).item() == 0

    branch.set_input("tx_ottanf", "2026-11", [1_000])
    fresh = sim.get_branch("offer_from_start")
    fresh.set_input("tx_ottanf", "2026-11", [1_000])

    # $1,000 beats $80 + $90 in November whether the election was cached or not.
    assert fresh.calculate("tx_ottanf_grant_month", 2026).item() == 11
    assert branch.calculate("tx_ottanf_grant_month", 2026).item() == 11
