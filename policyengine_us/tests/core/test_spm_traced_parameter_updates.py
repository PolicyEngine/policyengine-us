"""A traced root shares leaf updates with its lender but keeps its own views."""

import pytest
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation


def household(system):
    return Simulation(
        situation={
            "people": {"adult": {"age": {2026: 40}}},
            "households": {"h": {"members": ["adult"], "state_code": {2026: "TX"}}},
        },
        tax_benefit_system=system,
    )


@pytest.fixture(params=["lender", "traced"])
def policies(request):
    lender = CountryTaxBenefitSystem()
    simulation = household(lender)
    simulation.trace = True
    target = lender if request.param == "lender" else simulation.tax_benefit_system
    return lender, simulation, target


def test_shared_leaf_update_refreshes_traced_views(policies):
    lender, simulation, target = policies
    traced = simulation.tax_benefit_system
    root = traced.parameters
    # Warm both caches without calculating the household's deduction.
    lender_view = lender.get_parameters_at_instant(2026)
    original = lender_view.gov.irs.deductions.standard.amount.SINGLE
    assert original != 1
    view = traced.get_parameters_at_instant(2026)
    assert view.gov.irs.deductions.standard.amount.SINGLE == original
    assert root(2026) is view

    target.parameters.gov.irs.deductions.standard.amount.SINGLE.update(
        start=instant("2026-01-01"), value=1.0
    )

    assert lender.parameters(2026).gov.irs.deductions.standard.amount.SINGLE == 1
    # The lender keeps core's own cache of views.
    lender_cache = type(lender._parameters_at_instant_cache)
    assert not lender_cache.__module__.startswith("policyengine_us")

    direct = root(2026).gov.irs.deductions.standard.amount.SINGLE
    cached = traced.get_parameters_at_instant(
        2026
    ).gov.irs.deductions.standard.amount.SINGLE
    later = household(traced)
    fresh = later.calculate("standard_deduction", 2026)[0]
    first = simulation.calculate("standard_deduction", 2026)[0]
    assert (direct, cached, fresh, first) == (1, 1, 1, 1)

    # A copy of a traced root still shares the original's children.
    later.trace = True
    other = later.tax_benefit_system
    assert other.parameters(2026).gov.irs.deductions.standard.amount.SINGLE == 1
    root.gov.irs.deductions.standard.amount.SINGLE.update(period="2026", value=2)
    for sim in (simulation, later):
        updated = sim.tax_benefit_system.get_parameters_at_instant(2026)
        assert updated.gov.irs.deductions.standard.amount.SINGLE == 2
        assert updated.tracer is sim.tracer
        assert sim.calculate("standard_deduction", 2026)[0] == 1


def test_reform_after_traced_read_stays_private(policies):
    lender, simulation, target = policies
    traced = simulation.tax_benefit_system
    original = simulation.calculate("standard_deduction", 2026)[0]
    assert original != 1
    joint = traced.parameters(2026).gov.irs.deductions.standard.amount.JOINT

    reform = Reform.from_dict(
        {"gov.irs.deductions.standard.amount.SINGLE": {"2026": 1}}
    )
    reformed = reform(target)
    assert household(reformed).calculate("standard_deduction", 2026)[0] == 1

    assert simulation.calculate("standard_deduction", 2026)[0] == original
    for system in (lender, traced):
        assert (
            system.parameters(2026).gov.irs.deductions.standard.amount.SINGLE
            == original
        )
    for system in (lender, traced, reformed):
        assert system.parameters(2026).gov.irs.deductions.standard.amount.JOINT == joint
