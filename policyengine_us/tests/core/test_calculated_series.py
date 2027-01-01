"""The indexes, forecasts and amounts per person that policyengine-us calculates.

Each is a calculated parameter: its file names the function in
``policyengine_us.parameter_calculations`` that gives its values, and the
parameters the function reads. Core calculates it while it builds the law's
parameters, and again after a reform that changes what it reads. So a reform to
a price index, a forecast or a national total reaches every parameter that
grows from it, however the reform is given.
"""

import pytest
from policyengine_core.parameters import Parameter
from policyengine_core.parameters.parameter_at_instant import ParameterAtInstant
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system

SITUATION = {"people": {"person": {"age": {2026: 40}}}}

TAX_YEAR_PROJECTION = "gov.bls.cpi.tax_year_projection.c_cpi_u"
CPI_U = "gov.bls.cpi.cpi_u"
IRS_INDEX = "gov.irs.uprating"
FEDERAL_BRACKET = "gov.irs.income.bracket.thresholds.1.SINGLE"
MONTANA_TUITION_CAP = "gov.states.mt.tax.income.subtractions.tuition.cap"
CALIFORNIA_BRACKET = "gov.states.ca.tax.income.rates.single[1].threshold"
SINGLE_STANDARD_DEDUCTION = "gov.irs.deductions.standard.amount.SINGLE"
# An input whose values grow with the CPI-U.
CPI_U_INPUT = "bond_assets"

# The tax-year projection of C-CPI-U held at one level from 2027: the index for
# 2028 is then the one for 2027 (26 U.S.C. 1(f)(6)(B), with the windows after
# the last observed month spliced onto the projection by its growth), so the
# federal brackets stop growing after 2027.
FLAT_TAX_YEAR_PROJECTION = {TAX_YEAR_PROJECTION: {"2027-01-01.2100-12-31": 200}}
# CPI-U at 400 from February 2027, about a fifth above its projection.
HIGHER_CPI_U = {CPI_U: {"2027-02-01.2100-12-31": 400}}
# The IRS index for 2028, which California's price index grows from.
HIGHER_IRS_INDEX = {IRS_INDEX: {"2028-01-01.2028-12-31": 205.4}}


def reform_of(changes):
    return Reform.from_dict(changes, country_id="us")


def given_to_a_new_simulation(changes):
    return Simulation(situation=SITUATION, reform=reform_of(changes))


def applied_to_a_simulation(changes):
    simulation = Simulation(situation=SITUATION)
    simulation.apply_reform(reform_of(changes))
    return simulation


def given_with_a_system(changes):
    return Simulation(
        situation=SITUATION, tax_benefit_system=system, reform=reform_of(changes)
    )


def given_to_the_system(changes):
    return reform_of(changes)(system)


WAYS = {
    "Simulation(reform=...)": given_to_a_new_simulation,
    "simulation.apply_reform": applied_to_a_simulation,
    "Simulation(tax_benefit_system=..., reform=...)": given_with_a_system,
    "Reform(system)": given_to_the_system,
}


def parameters_of(policy):
    """The parameters of a simulation, or of a tax-benefit system."""
    return getattr(policy, "tax_benefit_system", policy).parameters


def value(parameters, path, year):
    return parameters.get_child(path)(f"{year}-01-01")


def moved(policy, path, year):
    return value(parameters_of(policy), path, year) != value(
        system.parameters, path, year
    )


@pytest.mark.parametrize(
    "changes, way",
    [(FLAT_TAX_YEAR_PROJECTION, way) for way in WAYS]
    + [
        (HIGHER_CPI_U, "Simulation(reform=...)"),
        (HIGHER_IRS_INDEX, "Simulation(reform=...)"),
    ],
    ids=[f"tax-year C-CPI-U, {way}" for way in WAYS] + ["CPI-U", "IRS index"],
)
def test_index_reform_reaches_tax_brackets_and_inputs(changes, way):
    policy = WAYS[way](changes)
    if changes is FLAT_TAX_YEAR_PROJECTION:
        # The 2028 brackets grow from the IRS index, which the projection gives.
        assert moved(policy, FEDERAL_BRACKET, 2028)
        assert moved(policy, IRS_INDEX, 2028)
    elif changes is HIGHER_CPI_U:
        # Montana's index is the CPI-U for June of the year before.
        assert moved(policy, MONTANA_TUITION_CAP, 2028)
        situation = {
            "people": {"person": {"age": {2026: 40}, CPI_U_INPUT: {2026: 1e5}}}
        }
        law = Simulation(situation=situation)
        reformed = Simulation(situation=situation, reform=reform_of(changes))
        assert (
            reformed.calculate(CPI_U_INPUT, 2028)[0]
            != law.calculate(CPI_U_INPUT, 2028)[0]
        )
    else:
        # California's price index grows from the IRS index, and its income tax
        # amounts from California's price index.
        assert moved(policy, CALIFORNIA_BRACKET, 2028)
        assert not moved(policy, CALIFORNIA_BRACKET, 2027)


C_CPI_U = "gov.bls.cpi.c_cpi_u"
OREGON_CTC_INDEX = "gov.states.or.tax.income.credits.ctc.cpi"
MONTANA_TUITION_INDEX = "gov.states.mt.tax.income.subtractions.tuition.cpi"


def _values_by_year(parameters, path, years):
    node = parameters.get_child(path)
    return {year: node(f"{year}-01-01") for year in years}


def test_a_price_index_reform_is_not_an_observation():
    """The monthly series hold BLS observations, then CBO's projections on
    February 1. A reform's value on another day is not an observation, so the
    indexes of the years before it keep their values.

    C-CPI-U set to its own value for January 2030 alone changes nothing, and
    CPI-U raised from January 2030 leaves Oregon's and Montana's indexes for
    the years that read CPI-U before 2030 as they are.
    """
    years = range(2025, 2101)
    own_value = system.parameters.get_child(C_CPI_U)("2030-01-01")
    same_value = system.derive_reform_system(
        {C_CPI_U: {"2030-01-01.2030-01-31": own_value}}
    )
    assert _values_by_year(same_value.parameters, IRS_INDEX, years) == (
        _values_by_year(system.parameters, IRS_INDEX, years)
    )
    higher = 1.2 * system.parameters.get_child(CPI_U)("2030-01-01")
    raised = system.derive_reform_system({CPI_U: {"2030-01-01.2100-12-31": higher}})
    for path in (OREGON_CTC_INDEX, MONTANA_TUITION_INDEX):
        before = range(2025, 2030)
        assert _values_by_year(raised.parameters, path, before) == (
            _values_by_year(system.parameters, path, before)
        ), path


def test_a_reform_to_a_later_august_is_not_a_published_one():
    """The C-CPI-U medical care index grows with CBO's projection after the
    last published August, 2026. A reform from January 2030 doesn't make the
    Augusts of 2027 to 2029 published, so the tax years that read them keep
    their values."""
    august = "gov.bls.cpi.c_cpi_u_medical_care_august"
    index = "gov.irs.indexing.medical_care_c_cpi_u"
    higher = 1.2 * system.parameters.get_child(august)("2026-08-01")
    raised = system.derive_reform_system({august: {"2030-01-01.2100-12-31": higher}})
    years = range(2025, 2031)
    assert _values_by_year(raised.parameters, index, years) == (
        _values_by_year(system.parameters, index, years)
    )


@pytest.mark.parametrize(
    "earlier_reform",
    [None, {SINGLE_STANDARD_DEDUCTION: {"2026-01-01.2026-12-31": 20_000}}],
    ids=["the law's tree", "a reformed tree"],
)
def test_a_traced_simulation_records_a_reform_as_a_reform(earlier_reform):
    """A traced simulation's tree has a shallow copy of its top node, whose
    children name the earlier top node as their parent. A reform applied then
    still counts as the reform's, not the law's: the C-CPI-U reform for
    January 2030 alone leaves the IRS index for 2029 as it is."""
    own_value = system.parameters.get_child(C_CPI_U)("2030-01-01")
    if earlier_reform is None:
        simulation = Simulation(situation=SITUATION)
    else:
        simulation = Simulation(situation=SITUATION, reform=reform_of(earlier_reform))
    simulation.trace = True
    root = simulation.tax_benefit_system.parameters
    assert root.gov.parent is not root
    simulation.apply_reform(reform_of({C_CPI_U: {"2030-01-01.2030-01-31": own_value}}))
    reformed = simulation.tax_benefit_system.parameters.get_child(IRS_INDEX)
    assert reformed("2029-01-01") == (
        system.parameters.get_child(IRS_INDEX)("2029-01-01")
    )


# A bound that ``extend_ar_income_tax_uprating`` writes, in a build step.
ARKANSAS_BOUND = (
    "gov.states.ar.tax.income.rates.main.high_income.bracket_adjustment[1].threshold"
)


def test_the_deprecated_law_copy_of_a_reformed_parameter_holds_the_law():
    """``parameters.baseline`` of a parameter that a reform sets gives the
    law's values, those that policyengine-us's build steps write among them.
    Core keeps a parameter's values from before a step only for a step that
    runs again after a reform, and policyengine-us declares none."""
    assert not any(
        step.runs_again_after_changes for step in type(system).parameter_steps
    )
    reformed = system.derive_reform_system(
        {ARKANSAS_BOUND: {"2027-01-01.2027-12-31": 1}}
    )
    with pytest.deprecated_call():
        law_copy = reformed.parameters.baseline.get_child(ARKANSAS_BOUND)
    law = system.parameters.get_child(ARKANSAS_BOUND)
    for year in (2026, 2027, 2028, 2035):
        assert law_copy(f"{year}-01-01") == law(f"{year}-01-01")


class AddsAnAmountThatGrowsPerPerson(Reform):
    """Adds an amount that grows with employment income per person.

    No parameter of the law grows from that series: only input variables do.
    """

    def apply(self):
        self.modify_parameters(add_an_amount_that_grows_per_person)


PER_PERSON_SERIES = "calibration.gov.irs.soi.employment_income_per_capita"
ADDED_AMOUNT = "gov.contrib.added_amount_per_person"


def add_an_amount_that_grows_per_person(parameters):
    amount = Parameter(
        ADDED_AMOUNT,
        {
            "description": "An amount a reform adds.",
            "values": {"2026-01-01": 1_000},
            "metadata": {"unit": "currency-USD", "uprating": PER_PERSON_SERIES},
        },
    )
    parameters.gov.contrib.add_child("added_amount_per_person", amount)
    return parameters


def test_a_reform_adds_an_amount_that_grows_from_a_series_per_person():
    simulation = Simulation(situation=SITUATION, reform=AddsAnAmountThatGrowsPerPerson)
    parameters = simulation.tax_benefit_system.parameters
    series = parameters.get_child(PER_PERSON_SERIES)
    expected = 1_000 * (series("2027-01-01") / series("2026-01-01"))
    assert value(parameters, ADDED_AMOUNT, 2027) == pytest.approx(expected, rel=1e-12)
    assert value(parameters, ADDED_AMOUNT, 2027) != 1_000


class SetsTheStandardDeductionForGood(Reform):
    """Gives the single standard deduction one value from 2026, in a new list."""

    def apply(self):
        self.modify_parameters(assign_one_standard_deduction)


def assign_one_standard_deduction(parameters):
    deduction = parameters.get_child(SINGLE_STANDARD_DEDUCTION)
    deduction.values_list = [
        ParameterAtInstant(deduction.name, "2026-01-01", data=20_000)
    ]
    return parameters


@pytest.mark.parametrize(
    "way",
    ["Simulation(reform=...)", "simulation.apply_reform"],
)
def test_an_assigned_list_holds_in_later_years(way):
    if way == "Simulation(reform=...)":
        simulation = Simulation(
            situation=SITUATION, reform=SetsTheStandardDeductionForGood
        )
    else:
        simulation = Simulation(situation=SITUATION)
        simulation.apply_reform(SetsTheStandardDeductionForGood)
    parameters = simulation.tax_benefit_system.parameters
    for year in (2026, 2027, 2030):
        assert value(parameters, SINGLE_STANDARD_DEDUCTION, year) == 20_000
