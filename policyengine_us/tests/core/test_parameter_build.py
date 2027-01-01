"""How the US system's parameters are built, and what a reform changes in them.

The law's parameters are built once, by policyengine-core's sequence of steps
with this package's own steps in it (``CountryTaxBenefitSystem.parameter_steps``).
A reform then applies once, and every parameter that grows from an amount it
changed grows again.
"""

import pytest
from policyengine_core.parameters import Parameter, UpratingRule, read_uprating
from policyengine_core.parameters.value_sources import ValueSource
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import CountryTaxBenefitSystem, system

SINGLE_STANDARD_DEDUCTION = "gov.irs.deductions.standard.amount.SINGLE"
# A year whose amount the parameter file states.
DOUBLED_YEAR = 2027
# The first year whose amounts come from growth with an index.
GROWN_YEAR = 2028
IRS_INDEX = "gov.irs.uprating"
# The year whose index value the standard deduction's amount grows from.
IRS_BASE_YEAR = 2025

# Amounts that the law ties to another policy amount, such as the joint standard
# deduction to twice the single one, and that amount.
TIED_AMOUNTS = {
    "gov.irs.deductions.standard.amount.JOINT": SINGLE_STANDARD_DEDUCTION,
    "gov.irs.deductions.standard.amount.SURVIVING_SPOUSE": SINGLE_STANDARD_DEDUCTION,
    "gov.states.az.tax.income.deductions.standard.amount.JOINT": (
        "gov.states.az.tax.income.deductions.standard.amount.SINGLE"
    ),
    "gov.states.ut.tax.income.credits.taxpayer.phase_out.threshold.JOINT": (
        "gov.states.ut.tax.income.credits.taxpayer.phase_out.threshold.SINGLE"
    ),
    "gov.states.ut.tax.income.credits.taxpayer.phase_out.threshold.SURVIVING_SPOUSE": (
        "gov.states.ut.tax.income.credits.taxpayer.phase_out.threshold.SINGLE"
    ),
    "gov.states.ny.tax.income.deductions.itemized.phase_out.start.SEPARATE": (
        "gov.states.ny.tax.income.deductions.itemized.phase_out.start.JOINT"
    ),
    (
        "gov.hhs.medicaid.eligibility.long_term_care.financial.wa.medically_needy"
        ".income_level"
    ): "gov.ssa.ssi.amount.individual",
}

# Every price index, wage index and forecast that a parameter grows from.
INDEXES_AND_FORECASTS = {
    "calibration.gov.cbo.income_by_source.adjusted_gross_income",
    "calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita",
    "calibration.gov.cbo.income_by_source.employment_income",
    "calibration.gov.cbo.income_by_source.net_capital_gain",
    "calibration.gov.cbo.income_by_source.qualified_dividend_income",
    "calibration.gov.cbo.income_by_source.self_employment_income",
    "calibration.gov.cbo.income_by_source.taxable_interest_and_ordinary_dividends",
    "calibration.gov.cbo.income_by_source.taxable_pension_income",
    "calibration.gov.cbo.social_security",
    "calibration.gov.cbo.unemployment_compensation",
    "calibration.gov.census.populations.total",
    "calibration.gov.hhs.cms.chip_spending_per_enrollee",
    "calibration.gov.hhs.cms.medicare_part_a_deductible",
    "calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee",
    "calibration.gov.hhs.cms.medicare_part_b_premium_per_enrollee",
    "calibration.gov.hhs.medicare.per_capita_cost",
    "gov.aca.benchmark_premium_uprating",
    "gov.bls.cpi.cpi_u",
    "gov.bls.cpi.cpi_u_nsa_september_spliced",
    "gov.hhs.fpg_uprating",
    "gov.hhs.uprating",
    "gov.irs.indexing.c_cpi_u",
    "gov.irs.indexing.hsa_c_cpi_u",
    "gov.irs.indexing.medical_care_c_cpi_u",
    "gov.irs.uprating",
    "gov.local.ny.nyc.tax.income.credits.income_tax_elimination.cpi",
    "gov.ssa.nawi",
    "gov.ssa.uprating",
    "gov.states.ar.tax.income.uprating",
    "gov.states.ca.cpi",
    "gov.states.mt.tax.income.subtractions.tuition.cpi",
    "gov.states.ny.tax.income.deductions.itemized.phase_out.cpi",
    "gov.states.or.tax.income.credits.ctc.cpi",
    "gov.states.ut.tax.income.credits.taxpayer.cpi",
    "gov.states.vt.tax.income.cpi",
    "gov.states.wi.tax.income.cpi",
    "gov.usda.snap.uprating",
}


class DoublesTheStandardDeduction(Reform):
    """A reform whose result shows how many times it was applied."""

    def apply(self):
        self.modify_parameters(double_the_standard_deduction)


def double_the_standard_deduction(parameters):
    deduction = parameters.get_child(SINGLE_STANDARD_DEDUCTION)
    deduction.update(
        period=f"year:{DOUBLED_YEAR}:1",
        value=2 * deduction(f"{DOUBLED_YEAR}-01-01"),
    )
    return parameters


def value(policy, path, year):
    return policy.parameters.get_child(path)(f"{year}-01-01")


@pytest.mark.parametrize(
    "build",
    [
        lambda: CountryTaxBenefitSystem(reform=DoublesTheStandardDeduction),
        lambda: system.derive_reform_system(DoublesTheStandardDeduction),
        lambda: (
            Simulation(
                situation={"people": {"person": {"age": {DOUBLED_YEAR: 40}}}},
                reform=DoublesTheStandardDeduction,
            ).tax_benefit_system
        ),
    ],
    ids=["constructor", "derived", "simulation"],
)
def test_reform_that_doubles_a_value_applies_once(build):
    law_value = value(system, SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR)
    assert value(build(), SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR) == 2 * law_value


def test_irs_index_reform_reaches_brackets():
    """A higher price index raises the amounts that grow from it."""
    doubled_index = 2 * value(system, IRS_INDEX, IRS_BASE_YEAR)
    reformed = system.derive_reform_system(
        {IRS_INDEX: {f"year:{GROWN_YEAR}:1": doubled_index}}
    )
    # 26 U.S.C. 63(c)(7)(B)(ii) multiplies the 2025 amount by the index's change
    # since 2025, which the reform makes 2.
    base_amount = value(system, SINGLE_STANDARD_DEDUCTION, IRS_BASE_YEAR)
    assert value(reformed, SINGLE_STANDARD_DEDUCTION, GROWN_YEAR) == 2 * base_amount
    bracket = "gov.irs.income.bracket.thresholds.1.SINGLE"
    assert value(reformed, bracket, GROWN_YEAR) > value(system, bracket, GROWN_YEAR)
    # Amounts that the parameter files state stay.
    assert value(reformed, SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR) == value(
        system, SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR
    )


@pytest.mark.parametrize("amount", [0, 20_000])
def test_a_changed_amount_leaves_the_amounts_tied_to_it(amount):
    """A policy that sets one amount doesn't move the amounts tied to it in law."""
    changed_amounts = set(TIED_AMOUNTS.values())
    reformed = system.derive_reform_system(
        {path: {"2026-01-01": amount} for path in changed_amounts}
    )
    assert {value(reformed, path, GROWN_YEAR) for path in changed_amounts} == {amount}
    assert {path: value(reformed, path, GROWN_YEAR) for path in TIED_AMOUNTS} == {
        path: value(system, path, GROWN_YEAR) for path in TIED_AMOUNTS
    }


def test_no_parameter_grows_from_a_policy_amount():
    grows_from_another_amount = {}
    for parameter in system.parameters.get_descendants():
        growth = parameter.metadata.get("uprating")
        if not isinstance(parameter, Parameter) or growth is None:
            continue
        # Core reads the index from a plain path, the older form of block or the
        # four-part block alike.
        rule = read_uprating(growth, system, parameter).rule
        if not isinstance(rule, UpratingRule):
            continue
        source = rule.index.parameter
        if source not in INDEXES_AND_FORECASTS:
            grows_from_another_amount[parameter.name] = source
    assert not grows_from_another_amount, (
        "These parameters grow from a name that isn't in INDEXES_AND_FORECASTS. If "
        "it is another policy amount, a policy that changes that amount would move "
        "them too: make them grow from the index that the other amount grows from. "
        "If it is a new index or forecast, add its name to the list. "
        f"{grows_from_another_amount}"
    )


@pytest.mark.parametrize("passes_the_system", [True, False])
def test_a_simulations_reform_is_recorded_as_a_reform(passes_the_system):
    """Core can tell a reform's value from the law's in a simulation's parameters."""
    given_system = {"tax_benefit_system": system} if passes_the_system else {}
    simulation = Simulation(
        situation={"people": {"person": {"age": {DOUBLED_YEAR: 40}}}},
        reform={SINGLE_STANDARD_DEDUCTION: {f"year:{DOUBLED_YEAR}:1": 20_000}},
        **given_system,
    )
    reformed = simulation.tax_benefit_system.parameters.get_child(
        SINGLE_STANDARD_DEDUCTION
    )
    assert [
        entry.source
        for entry in reformed.values_list
        if entry.instant_str == f"{DOUBLED_YEAR}-01-01"
    ] == [ValueSource.REFORM]
    assert [change.value for change in reformed.reform_values] == [20_000]

    law = system.parameters.get_child(SINGLE_STANDARD_DEDUCTION)
    assert law.reform_values == ()
    assert ValueSource.REFORM not in {entry.source for entry in law.values_list}


@pytest.mark.parametrize("has_its_own_copy", [False, True])
def test_a_reform_applied_later_is_recorded_as_a_reform(has_its_own_copy):
    """The same when a reform is applied to a simulation that is already built.

    It reads the shared default parameters until then, or holds its own copy.
    """
    simulation = Simulation(
        situation={"people": {"person": {"age": {DOUBLED_YEAR: 40}}}},
        tax_benefit_system=system,
    )
    if has_its_own_copy:
        assert simulation.tax_benefit_system.detach_parameters()
    changes = {SINGLE_STANDARD_DEDUCTION: {f"year:{DOUBLED_YEAR}:1": 20_000}}
    simulation.apply_reform(Reform.from_dict(changes, country_id="us"))
    reformed = simulation.tax_benefit_system.parameters.get_child(
        SINGLE_STANDARD_DEDUCTION
    )
    assert [change.value for change in reformed.reform_values] == [20_000]
    assert system.parameters.get_child(SINGLE_STANDARD_DEDUCTION).reform_values == ()
