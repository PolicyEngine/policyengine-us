"""How the US system's parameters are built, and what a reform changes in them.

The law's parameters are built once, by policyengine-core's sequence of steps
with this package's own steps in it (``CountryTaxBenefitSystem.parameter_steps``).
A reform then applies once, and every parameter that grows from an amount it
changed grows again.
"""

import functools
from collections.abc import Mapping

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

# Every price index, wage index, forecast and total that a parameter grows from
# or a calculated parameter reads.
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
    "calibration.gov.hhs.cms.gdp_per_capita",
    "calibration.gov.hhs.cms.medicaid_spending_per_enrollee",
    "calibration.gov.hhs.cms.medicare_part_a_deductible",
    "calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee",
    "calibration.gov.hhs.cms.medicare_part_b_premium_per_enrollee",
    "calibration.gov.hhs.cms.medicare_part_d_base_beneficiary_premium_per_enrollee",
    "calibration.gov.hhs.cms.nhe_per_capita",
    "calibration.gov.hhs.cms.phi_excluding_medigap_per_enrollee",
    "calibration.gov.hhs.medicare.per_capita_cost",
    "gov.aca.benchmark_premium_uprating",
    "gov.bls.cpi.cpi_u",
    "gov.bls.cpi.cpi_u_nsa",
    "gov.bls.cpi.cpi_u_nsa_december",
    "gov.bls.cpi.cpi_u_nsa_september",
    "gov.bls.cpi.cpi_u_nsa_september_spliced",
    "gov.bls.cpi.cpi_w",
    "gov.bls.cpi.tax_year_projection.cpi_u",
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


SPOUSAL_STANDARDS = "gov.hhs.medicaid.eligibility.long_term_care.financial.federal"
MI_REDUCTION = "gov.states.mi.tax.income.credits.homestead_property_tax.reduction"
WI_STANDARD_DEDUCTION = "gov.states.wi.tax.income.deductions.standard"
# The policy amounts that calculated parameters start from, each with an amount
# that a policy might set for it from 2027. Each calculation holds a copy of the
# law's values of the amounts it starts from in its `arguments`, so such a
# policy moves none of the calculated amounts.
POLICY_AMOUNTS_THAT_CALCULATIONS_COPY = {
    f"{SPOUSAL_STANDARDS}.indexing.base_year": 1995,
    f"{SPOUSAL_STANDARDS}.indexing.reference_month": 6,
    f"{SPOUSAL_STANDARDS}.indexing.percentage_rounding_interval": 0.1,
    f"{SPOUSAL_STANDARDS}.csra.maximum_base": 90_000,
    f"{SPOUSAL_STANDARDS}.csra.minimum_base": 18_000,
    f"{SPOUSAL_STANDARDS}.mmmna.maximum_base": 2_250,
    "gov.hhs.medicaid.eligibility.long_term_care.home_equity.agricultural_limit": (
        2_000_000
    ),
    "gov.hhs.medicare.part_a.full_premium": 900,
    "gov.hhs.medicare.part_d.base_beneficiary_premium_percent": 0.3,
    # Below the projected rise in prices, so the cap binds.
    "gov.states.ar.tax.income.uprating_cap": 0.01,
    "gov.states.la.tax.income.deductions.standard.amount.SINGLE": 20_000,
    f"{MI_REDUCTION}.start": 90_000,
    f"{MI_REDUCTION}.rate": 0.05,
    f"{MI_REDUCTION}.increment": 2_000,
    f"{WI_STANDARD_DEDUCTION}.max.SINGLE": 20_000,
    f"{WI_STANDARD_DEDUCTION}.max.HEAD_OF_HOUSEHOLD": 27_000,
    f"{WI_STANDARD_DEDUCTION}.phase_out.single[1].rate": 0.2,
    f"{WI_STANDARD_DEDUCTION}.phase_out.head_of_household[1].rate": 0.3,
    f"{WI_STANDARD_DEDUCTION}.phase_out.single[1].threshold": 30_000,
}
# The years whose calculated amounts a policy from 2027 must leave.
POLICY_YEARS = range(2027, 2101)
# The amount each calculation's copy is of, by the calculation's function and
# the argument that holds the copy. Each spousal impoverishment standard starts
# from its own statutory base, the parameter named after it with `_base`.
COPIED_AMOUNTS = {
    ("home_equity_non_agricultural_limit", "agricultural_limit"): (
        "gov.hhs.medicaid.eligibility.long_term_care.home_equity.agricultural_limit"
    ),
    ("part_a_reduced_premium", "full_premium"): "gov.hhs.medicare.part_a.full_premium",
    ("part_d_irmaa_amount", "base_beneficiary_premium_percent"): (
        "gov.hhs.medicare.part_d.base_beneficiary_premium_percent"
    ),
    ("spousal_impoverishment_standard", "base"): "{calculated}_base",
    ("spousal_impoverishment_standard", "base_year"): (
        f"{SPOUSAL_STANDARDS}.indexing.base_year"
    ),
    ("spousal_impoverishment_standard", "reference_month"): (
        f"{SPOUSAL_STANDARDS}.indexing.reference_month"
    ),
    ("spousal_impoverishment_standard", "percentage_rounding_interval"): (
        f"{SPOUSAL_STANDARDS}.indexing.percentage_rounding_interval"
    ),
    (
        "arkansas_income_tax_index",
        "uprating_cap",
    ): "gov.states.ar.tax.income.uprating_cap",
    ("louisiana_multiple_of_single_deduction", "single"): (
        "gov.states.la.tax.income.deductions.standard.amount.SINGLE"
    ),
    ("michigan_household_resources_limit", "reduction_start"): f"{MI_REDUCTION}.start",
    ("michigan_household_resources_limit", "reduction_rate"): f"{MI_REDUCTION}.rate",
    ("michigan_household_resources_limit", "reduction_increment"): (
        f"{MI_REDUCTION}.increment"
    ),
    ("wisconsin_head_of_household_crossover", "single_maximum"): (
        f"{WI_STANDARD_DEDUCTION}.max.SINGLE"
    ),
    ("wisconsin_head_of_household_crossover", "head_of_household_maximum"): (
        f"{WI_STANDARD_DEDUCTION}.max.HEAD_OF_HOUSEHOLD"
    ),
    ("wisconsin_head_of_household_crossover", "single_phase_out_rate"): (
        f"{WI_STANDARD_DEDUCTION}.phase_out.single[1].rate"
    ),
    ("wisconsin_head_of_household_crossover", "head_of_household_phase_out_rate"): (
        f"{WI_STANDARD_DEDUCTION}.phase_out.head_of_household[1].rate"
    ),
    ("wisconsin_head_of_household_crossover", "single_phase_out_start"): (
        f"{WI_STANDARD_DEDUCTION}.phase_out.single[1].threshold"
    ),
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


def _calculated_parameters(parameters) -> dict[str, Parameter]:
    """Every parameter whose metadata names a function that calculates it."""
    return {
        parameter.name: parameter
        for parameter in parameters.get_descendants()
        if isinstance(parameter, Parameter) and "calculated" in parameter.metadata
    }


def test_no_calculated_parameter_reads_a_policy_amount():
    reads_a_policy_amount = {}
    for name, parameter in _calculated_parameters(system.parameters).items():
        inputs = set(parameter.metadata["calculated"].get("inputs", ()))
        if inputs - INDEXES_AND_FORECASTS:
            reads_a_policy_amount[name] = sorted(inputs - INDEXES_AND_FORECASTS)
    assert not reads_a_policy_amount, (
        "These calculated parameters name an input that isn't in "
        "INDEXES_AND_FORECASTS. Core calculates a parameter again after a policy "
        "changes one of its inputs, so if the input is another policy amount, a "
        "policy that changes that amount would move them: pass the amount's law "
        "values in `arguments` instead, as a copy with `copy_of`, `values` and, "
        "if it grows, its `uprating` block. If it is a new index, forecast or "
        f"total, add its name to the list. {reads_a_policy_amount}"
    )


def _values_by_year(parameter: Parameter) -> list:
    return [parameter(f"{year}-01-01") for year in POLICY_YEARS]


@functools.cache
def _law_calculated_values() -> dict[str, list]:
    return {
        name: _values_by_year(parameter)
        for name, parameter in _calculated_parameters(system.parameters).items()
    }


@pytest.mark.parametrize(
    "path, policy_amount", POLICY_AMOUNTS_THAT_CALCULATIONS_COPY.items()
)
def test_a_policy_amount_moves_no_calculated_amount(path, policy_amount):
    """A policy that sets an amount that calculations start from leaves every
    calculated amount at the law's, in every year to 2100.

    It would move the Louisiana standard deductions that are twice the single
    one, or make a Part D income-related amount or a Wisconsin phase-out
    threshold negative, if a calculation read the amount as an input.
    """
    reformed = system.derive_reform_system(
        {path: {"2027-01-01.2100-12-31": policy_amount}}
    )
    law = _law_calculated_values()
    moved = {}
    for name, parameter in _calculated_parameters(reformed.parameters).items():
        if name == path:
            continue
        for year, law_value, value in zip(
            POLICY_YEARS, law[name], _values_by_year(parameter)
        ):
            if value != law_value:
                moved[name] = (year, law_value, value)
                break
    assert not moved, (
        f"A policy that sets {path} moves these calculated amounts, each shown "
        f"with the first year it moves, the law's value and the policy's: {moved}"
    )


def _copies():
    """Each copy of a policy amount's law values in a calculation's
    ``arguments``: the calculated parameter, the argument's name and the copy."""
    for name, parameter in _calculated_parameters(system.parameters).items():
        arguments = parameter.metadata["calculated"].get("arguments", {})
        for argument, copy in arguments.items():
            if isinstance(copy, Mapping) and "copy_of" in copy:
                yield name, argument, copy


def test_each_copy_holds_its_amounts_law_values():
    """A copy holds the amount's last law values, the earlier ones from some
    date on, and the same growth block, so it has the values that core gives
    the amount without a policy."""
    copied = set()
    different = {}
    for name, argument, copy in _copies():
        source = system.parameters.get_child(copy["copy_of"])
        copied.add(source.name)
        values = {str(date): value for date, value in copy["values"].items()}
        law_values = {
            entry.instant_str: entry.value
            for entry in source.stated_values
            if entry.instant_str >= min(values)
        }
        if values != law_values:
            different[f"{name}: {argument} values"] = (values, law_values)
        if copy.get("uprating") != source.metadata.get("uprating"):
            different[f"{name}: {argument} uprating"] = (
                copy.get("uprating"),
                source.metadata.get("uprating"),
            )
    assert not different, (
        "These copies of a policy amount in a calculation's `arguments` differ "
        f"from the amount's file: copy them again from it. {different}"
    )
    assert copied == set(POLICY_AMOUNTS_THAT_CALCULATIONS_COPY)


def test_each_copy_is_of_the_amount_its_calculation_starts_from():
    """Each copy names the policy amount that its function reads it as, and
    each function's copies are all in `COPIED_AMOUNTS`."""
    wrong = {}
    copies_read = set()
    for name, argument, copy in _copies():
        function = system.parameters.get_child(name).metadata["calculated"]["function"]
        function_name = function.split(":")[-1]
        copies_read.add((function_name, argument))
        expected = COPIED_AMOUNTS.get((function_name, argument), "")
        expected = expected.format(calculated=name)
        if copy["copy_of"] != expected:
            wrong[f"{name}: {argument}"] = (copy["copy_of"], expected)
    assert not wrong, (
        "These copies name another amount than the one their calculation "
        f"starts from (copy_of, expected): {wrong}"
    )
    assert copies_read == set(COPIED_AMOUNTS)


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
