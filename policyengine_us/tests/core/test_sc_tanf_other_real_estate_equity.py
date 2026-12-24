import pytest
from policyengine_core.errors import PeriodMismatchError, SituationParsingError
from policyengine_core.simulations import Simulation

from policyengine_us.system import CountryTaxBenefitSystem


def _base_sc_situation(override=None):
    unit = {"members": ["parent", "child"], "spm_unit_cash_assets": {2026: 0}}
    if override is not None:
        unit["sc_tanf_other_real_estate_equity_override"] = override
    return {
        "people": {"parent": {"age": {2026: 35}}, "child": {"age": {2026: 8}}},
        "spm_units": {"unit": unit},
        "households": {
            "household": {
                "members": ["parent", "child"],
                "state_code": {2026: "SC"},
                "household_other_real_estate_equity": {2026: 2_600},
            }
        },
    }


def test_sc_tanf_override_monthly_annual_mixed_and_branch_isolation():
    tbs = CountryTaxBenefitSystem()

    # February monthly scalar and explicit annual override both pay $356.
    for ov in ({"2026-02": 0}, {"2026": 0}):
        sim = Simulation(tax_benefit_system=tbs, situation=_base_sc_situation(ov))
        assert float(sim.calculate("sc_tanf", "2026-02")[0]) == 356.0

    # Warmed branch override isolates parent simulation.
    sim_base = Simulation(tax_benefit_system=tbs, situation=_base_sc_situation())
    assert float(sim_base.calculate("sc_tanf", "2026-02")[0]) == 0.0
    branch = sim_base.get_branch("override_zero")
    branch.set_input("sc_tanf_other_real_estate_equity_override", "2026", [0.0])
    assert float(branch.calculate("sc_tanf", "2026-02")[0]) == 356.0
    assert float(sim_base.calculate("sc_tanf", "2026-02")[0]) == 0.0


def test_sc_tanf_override_rejects_eternity_and_multi_month_selectors():
    tbs = CountryTaxBenefitSystem()

    with pytest.raises((PeriodMismatchError, SituationParsingError)):
        Simulation(
            tax_benefit_system=tbs, situation=_base_sc_situation({"ETERNITY": 0})
        )

    sim_mm = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sc_situation({"month:2026-01:3": 0}),
    )
    with pytest.raises(ValueError, match="multi-month"):
        sim_mm.calculate("sc_tanf", "2026-01")


def test_sc_tanf_three_way_proration_fractional_cent_over_limit_denied():
    tbs = CountryTaxBenefitSystem()
    sit = {
        "people": {
            f"{role}{i}": {"age": {2026: 30 if role == "p" else 5}}
            for i in (1, 2, 3)
            for role in ("p", "c")
        },
        "spm_units": {
            f"u{i}": {
                "members": [f"p{i}", f"c{i}"],
                "spm_unit_cash_assets": {2026: 100.10},
            }
            for i in (1, 2, 3)
        },
        "households": {
            "hh": {
                "members": ["p1", "c1", "p2", "c2", "p3", "c3"],
                "state_code": {2026: "SC"},
                # $7,199.71 / 3 + $100.10 = $2,500.003333... > $2,500
                "household_other_real_estate_equity": {2026: 7_199.71},
            }
        },
    }
    sim = Simulation(tax_benefit_system=tbs, situation=sit)
    assert list(sim.calculate("sc_tanf_resources_eligible", "2026-01")) == [
        False,
        False,
        False,
    ]
