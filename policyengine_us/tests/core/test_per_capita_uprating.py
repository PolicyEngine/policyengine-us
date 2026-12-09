"""Dollar inputs uprate by per-capita growth, so weighted totals track the
national totals they follow instead of counting population growth twice."""

import copy
import gc
import importlib
from functools import lru_cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.data.economic_assumptions import (
    MICRODATA_UPRATING_OVERRIDES,
    _resolve_uprating_parameter,
    extend_single_year_dataset,
)
from policyengine_us.parameters.uprating_extensions import (
    round_social_security_amount,
)
from policyengine_us.reforms.ssa import apply_trustees_2025_economic_assumptions
from policyengine_us.model_api import YEAR, Person, Variable
from policyengine_us.spm import (
    mark_tree_shared,
    tree_is_shared,
    share_spm_policy,
    with_parameter_barrier,
)
from policyengine_us.system import (
    _open_series_checks,
    _written_series,
    apply_refusing_series_writes,
    dataset_extension_system,
    refresh_per_capita_series_after_reform,
    refresh_stale_per_capita_series,
    system,
)
from policyengine_us.tests.microsimulation.data.fixtures.test_extend_single_year_dataset import (  # noqa: E501
    MockSystem,
    MockVariable,
    build_mock_parameters,
)
from policyengine_us.tools.per_capita_uprating import (
    DERIVED_FROM,
    DerivedSeriesWriteError,
    PER_CAPITA_SUFFIX,
    POPULATION_PATH,
    _add_per_capita_parameter,
    _find,
    _is_unclassified_calibration_path,
    add_per_capita_uprating,
    check_per_capita_series_is_current,
    derived_per_capita_series,
    is_national_total_path,
    per_capita_path,
    per_capita_series_state,
    put_back_per_capita_series,
    refuse_series_keys,
    stale_per_capita_series,
    written_per_capita_series,
)

SOI_EMPLOYMENT = "calibration.gov.irs.soi.employment_income"
CBO_AGI = "calibration.gov.cbo.income_by_source.adjusted_gross_income"
CMS_MOOP = "calibration.gov.hhs.cms.moop_per_capita"
CMS_ESI = "calibration.gov.hhs.cms.esi_premium_per_enrollee"
CMS_DIRECT_PURCHASE = "calibration.gov.hhs.cms.direct_purchase_premium_per_enrollee"
CMS_PART_B = "calibration.gov.hhs.cms.medicare_part_b_premium_per_enrollee"
CPI_U = "gov.bls.cpi.cpi_u"
YEARS = (2025, 2030, 2035)
BASE_YEAR = 2024


def _value(path, year, parameters=None):
    parameters = system.parameters if parameters is None else parameters
    return get_parameter(parameters, path)(f"{year}-01-01")


def _growth(path, year, parameters=None):
    return _value(path, year, parameters) / _value(path, BASE_YEAR, parameters)


@pytest.mark.parametrize(
    "path, expected",
    [
        (SOI_EMPLOYMENT, True),
        (CBO_AGI, True),
        ("calibration.gov.cbo.unemployment_compensation", True),
        (CMS_MOOP, False),
        (CMS_ESI, False),
        (CMS_DIRECT_PURCHASE, False),
        (CMS_PART_B, False),
        (CPI_U, False),
        (POPULATION_PATH, False),
        (per_capita_path(SOI_EMPLOYMENT), False),
        # A state total and a head count: national population is the wrong
        # denominator, so these are not treated as national totals.
        ("calibration.gov.aca.spending.state.AL", False),
        ("calibration.gov.aca.enrollment.state.AK", False),
        ("gov.ssa.nawi", False),
        (None, False),
    ],
)
def test_national_total_paths_are_identified(path, expected):
    assert is_national_total_path(path) is expected


def test_no_variable_uprates_by_a_national_total():
    offenders = {
        variable.name: variable.uprating
        for variable in system.variables.values()
        if is_national_total_path(variable.uprating)
    }
    assert offenders == {}


@pytest.mark.parametrize(
    "variable, expected",
    [
        ("employment_income_before_lsr", per_capita_path(SOI_EMPLOYMENT)),
        ("charitable_cash_donations", per_capita_path(CBO_AGI)),
        ("miscellaneous_income", per_capita_path(CBO_AGI)),
        ("other_medical_expenses", CMS_MOOP),
        ("employer_sponsored_insurance_premiums", CMS_ESI),
        ("health_insurance_premiums", CMS_DIRECT_PURCHASE),
        ("medicare_part_b_premiums_reported", CMS_PART_B),
        ("child_support_expense", CPI_U),
        ("household_weight", POPULATION_PATH),
    ],
)
def test_variables_point_at_the_expected_series(variable, expected):
    assert system.variables[variable].uprating == expected


def test_every_per_capita_series_is_its_total_over_population():
    paths = {
        variable.uprating
        for variable in system.variables.values()
        if variable.uprating and variable.uprating.endswith(PER_CAPITA_SUFFIX)
    }
    totals = {path[: -len(PER_CAPITA_SUFFIX)] for path in paths} - {
        # CMS publishes this series per capita; it has no total to divide.
        CMS_MOOP[: -len(PER_CAPITA_SUFFIX)]
    }
    assert len(totals) >= 18
    for total in totals:
        for year in (2015, 2017, BASE_YEAR, *YEARS, 2050):
            expected = _value(total, year) / _value(POPULATION_PATH, year)
            assert _value(per_capita_path(total), year) == pytest.approx(
                expected, rel=1e-12
            )


def test_microdata_overrides_resolve_to_per_capita_series():
    for column, path in MICRODATA_UPRATING_OVERRIDES.items():
        resolved = _resolve_uprating_parameter(system.parameters, path)
        assert resolved is not None, column
        if is_national_total_path(path):
            assert resolved.name == per_capita_path(path), column
        else:
            assert resolved.name == path, column


def _tiny_dataset():
    person = pd.DataFrame(
        {
            "person_id": [1, 2, 3, 4],
            "person_household_id": [1, 1, 2, 3],
            "employment_income_before_lsr": [50_000.0, 0.0, 120_000.0, 30_000.0],
            "charitable_cash_donations": [1_200.0, 0.0, 30_000.0, 900.0],
            "other_medical_expenses": [500.0, 250.0, 4_000.0, 0.0],
            "child_support_expense": [0.0, 0.0, 6_000.0, 0.0],
            "age": [40.0, 8.0, 55.0, 70.0],
        }
    )
    household = pd.DataFrame(
        {
            "household_id": [1, 2, 3],
            "household_weight": [1_000.0, 2_500.0, 400.0],
        }
    )
    return USSingleYearDataset(
        person=person,
        household=household,
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2, 3]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2, 3]}),
        family=pd.DataFrame({"family_id": [1, 2, 3]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2, 3, 4]}),
        time_period=BASE_YEAR,
    )


def _weighted_total(dataset, column):
    weights = dataset.household.set_index("household_id")["household_weight"]
    person_weights = dataset.person["person_household_id"].map(weights)
    return float((dataset.person[column] * person_weights).sum())


@lru_cache(maxsize=1)
def _extended():
    return extend_single_year_dataset(_tiny_dataset(), end_year=2035, system=system)


@pytest.mark.parametrize("year", YEARS)
def test_extended_dataset_totals_track_national_totals(year):
    base, later = _extended().datasets[BASE_YEAR], _extended().datasets[year]

    def growth(column):
        return _weighted_total(later, column) / _weighted_total(base, column)

    population = _growth(POPULATION_PATH, year)
    assert later.household["household_weight"].sum() / base.household[
        "household_weight"
    ].sum() == pytest.approx(population, rel=1e-9)
    # National totals: the weighted total follows the total itself.
    assert growth("employment_income_before_lsr") == pytest.approx(
        _growth(SOI_EMPLOYMENT, year), rel=1e-9
    )
    assert growth("charitable_cash_donations") == pytest.approx(
        _growth(CBO_AGI, year), rel=1e-9
    )
    # Per-person rates and price indices: amounts follow the series and the
    # weights add population growth.
    assert growth("other_medical_expenses") == pytest.approx(
        _growth(CMS_MOOP, year) * population, rel=1e-9
    )
    assert growth("child_support_expense") == pytest.approx(
        _growth(CPI_U, year) * population, rel=1e-9
    )
    # Inputs without an uprating parameter carry over unchanged.
    assert later.person["age"].tolist() == base.person["age"].tolist()


def test_extension_grows_philadelphia_taxable_wages_with_wages():
    """When a dataset sets a resident's Philadelphia taxable wages to their
    wages floored at zero, extension keeps that relation in every later year,
    because both inputs follow the employment income series."""
    dataset = _tiny_dataset()
    person = dataset.person
    person["employment_income_before_lsr"] = [50_000.0, -2_000.0, 120_000.0, 0.0]
    person["pa_philadelphia_wage_tax_taxable_wages"] = person[
        "employment_income_before_lsr"
    ].clip(lower=0)
    extended = extend_single_year_dataset(dataset, end_year=2035, system=system)
    for year in range(BASE_YEAR + 1, 2036):
        later = extended.datasets[year].person
        wages = later["employment_income_before_lsr"].clip(lower=0).tolist()
        taxable_wages = later["pa_philadelphia_wage_tax_taxable_wages"].tolist()
        assert taxable_wages == pytest.approx(wages, rel=1e-12), year


@settings(max_examples=10, deadline=None)
@given(
    st.lists(
        st.floats(min_value=-1e7, max_value=1e7, allow_nan=False, allow_infinity=False),
        min_size=4,
        max_size=4,
    )
)
def test_extension_keeps_philadelphia_taxable_wages_at_floored_wages(wages):
    """For any wages, taxable wages set to wages floored at zero keep that
    relation in every extended year."""
    dataset = _tiny_dataset()
    person = dataset.person
    person["employment_income_before_lsr"] = wages
    person["pa_philadelphia_wage_tax_taxable_wages"] = person[
        "employment_income_before_lsr"
    ].clip(lower=0)
    extended = extend_single_year_dataset(dataset, end_year=2036, system=system)
    for year in range(BASE_YEAR + 1, 2037):
        later = extended.datasets[year].person
        floored = later["employment_income_before_lsr"].clip(lower=0).tolist()
        taxable = later["pa_philadelphia_wage_tax_taxable_wages"].tolist()
        assert taxable == pytest.approx(floored, rel=1e-12), year


def test_simulation_uprating_tracks_national_totals():
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {BASE_YEAR: 40},
                    "employment_income_before_lsr": {BASE_YEAR: 50_000},
                }
            },
            "households": {
                "household": {
                    "members": ["adult"],
                    "household_weight": {BASE_YEAR: 1_000},
                }
            },
        }
    )
    for year in YEARS:
        income = simulation.calculate("employment_income_before_lsr", year)[0]
        weight = simulation.calculate("household_weight", year)[0]
        assert income / 50_000 == pytest.approx(
            _growth(per_capita_path(SOI_EMPLOYMENT), year), rel=1e-6
        )
        assert (income * weight) / (50_000 * 1_000) == pytest.approx(
            _growth(SOI_EMPLOYMENT, year), rel=1e-6
        )


class _LargerPopulation(Reform):
    def apply(self):
        def modify(parameters):
            population = get_parameter(parameters, POPULATION_PATH)
            # System init applies a reform twice, so set an absolute value.
            population.update(
                period="year:2030-01-01:1",
                value=_value(POPULATION_PATH, 2030) * 2,
            )
            return parameters

        self.modify_parameters(modify)


def test_reform_to_population_reaches_per_capita_series():
    reformed = CountryTaxBenefitSystem(reform=_LargerPopulation).parameters
    path = per_capita_path(SOI_EMPLOYMENT)
    assert _value(path, 2030, reformed) == pytest.approx(
        _value(path, 2030) / 2, rel=1e-12
    )
    assert _value(path, 2029, reformed) == pytest.approx(_value(path, 2029), rel=1e-12)


class _Trustees2025(Reform):
    def apply(self):
        def modify(parameters):
            apply_trustees_2025_economic_assumptions(parameters)
            return parameters

        self.modify_parameters(modify)


@lru_cache(maxsize=1)
def _trustees_parameters():
    return CountryTaxBenefitSystem(reform=_Trustees2025).parameters


def test_trustees_long_run_incomes_grow_with_average_wages():
    """The Trustees scenario ages each record's income with the average wage
    after the CBO window; population growth belongs to the weights."""
    parameters = _trustees_parameters()
    path = per_capita_path(SOI_EMPLOYMENT)
    for year in (2040, 2050):
        wage_growth = _value("gov.ssa.nawi", year, parameters) / _value(
            "gov.ssa.nawi", year - 1, parameters
        )
        per_record_growth = _value(path, year, parameters) / _value(
            path, year - 1, parameters
        )
        assert per_record_growth == pytest.approx(wage_growth, rel=1e-9)


def test_trustees_long_run_holds_after_the_population_series_ends():
    """Population is flat after 2055, so totals and per-record incomes both
    grow with the average wage alone."""
    parameters = _trustees_parameters()
    path = per_capita_path(SOI_EMPLOYMENT)
    assert _value(POPULATION_PATH, 2060, parameters) == _value(
        POPULATION_PATH, 2056, parameters
    )
    wage_growth = _value("gov.ssa.nawi", 2060, parameters) / _value(
        "gov.ssa.nawi", 2059, parameters
    )
    for series in (path, SOI_EMPLOYMENT):
        growth = _value(series, 2060, parameters) / _value(series, 2059, parameters)
        assert growth == pytest.approx(wage_growth, rel=1e-9)
    assert _value(path, 2060, parameters) == pytest.approx(
        _value(SOI_EMPLOYMENT, 2060, parameters)
        / _value(POPULATION_PATH, 2060, parameters),
        rel=1e-12,
    )


def _wage_indexed_amounts(parameters):
    social_security = parameters.gov.ssa.social_security
    bend_points = social_security.pia.formula_factors.brackets
    return {
        "wage_base": social_security.wage_base,
        "quarters_of_coverage_threshold": social_security.quarters_of_coverage_threshold,
        "exempt_amount_under_fra": social_security.earnings_test.exempt_amount_under_fra,
        "exempt_amount_year_of_fra": social_security.earnings_test.exempt_amount_year_of_fra,
        "bend_point_1": bend_points[1].threshold,
        "bend_point_2": bend_points[2].threshold,
        "sga_non_blind": parameters.gov.ssa.sga.non_blind,
        "sga_blind": parameters.gov.ssa.sga.blind,
    }


def test_trustees_wage_indexed_amounts_follow_the_trustees_nawi():
    """The scenario re-derives the wage base and the other wage-indexed
    amounts from its own cap and NAWI (#10452). The Trustees NAWI first
    differs from CBO's in 2034, which sets the 2036 amounts, so earlier years
    match the baseline."""
    parameters = _trustees_parameters()
    cap = parameters.gov.irs.payroll.social_security.cap
    trustees = _wage_indexed_amounts(parameters)
    baseline = _wage_indexed_amounts(system.parameters)
    for year in range(2027, 2101):
        assert trustees["wage_base"](f"{year}-01-01") == cap(f"{year}-01-01")
    for name, parameter in trustees.items():
        for year in range(2027, 2036):
            assert parameter(f"{year}-01-01") == baseline[name](f"{year}-01-01"), (
                name,
                year,
            )
    nawi = parameters.gov.ssa.nawi
    for year in (2036, 2040, 2100):
        assert trustees["bend_point_1"](f"{year}-01-01") == (
            round_social_security_amount(
                180 * nawi(f"{year - 2}-01-01") / nawi("1977-01-01"), 1
            )
        )
    assert trustees["wage_base"]("2036-01-01") != baseline["wage_base"]("2036-01-01")


def test_smi_threshold_keeps_pace_with_default_incomes():
    """HHS state median income is projected from 2027; it must grow like the
    incomes tested against it, or eligibility drifts with population."""
    for year in (2028, 2030, 2035, 2040):
        threshold = _value("gov.hhs.smi.amount.CA", year) / _value(
            "gov.hhs.smi.amount.CA", 2027
        )
        income = _value(per_capita_path(CBO_AGI), year) / _value(
            per_capita_path(CBO_AGI), 2027
        )
        assert threshold == pytest.approx(income, rel=1e-9)


def test_derived_series_are_reachable_through_at_instant_views():
    node = system.parameters("2030-01-01").calibration.gov.irs.soi
    assert node.employment_income_per_capita == pytest.approx(
        _value(per_capita_path(SOI_EMPLOYMENT), 2030)
    )


def test_derived_series_are_marked_and_cms_series_is_untouched():
    derived = get_parameter(system.parameters, per_capita_path(SOI_EMPLOYMENT))
    assert derived.metadata[DERIVED_FROM] == SOI_EMPLOYMENT
    cms = get_parameter(system.parameters, CMS_MOOP)
    assert DERIVED_FROM not in cms.metadata
    assert cms.file_path is not None


def test_rebuilds_reforms_and_stale_edits_after_init():
    fresh = CountryTaxBenefitSystem()
    path = per_capita_path(SOI_EMPLOYMENT)
    before = _value(path, 2030, fresh.parameters)

    # Rebuilding is a no-op.
    uprating = {v.name: v.uprating for v in fresh.variables.values()}
    add_per_capita_uprating(fresh)
    assert {v.name: v.uprating for v in fresh.variables.values()} == uprating
    assert _value(path, 2030, fresh.parameters) == before

    # A reform applied after init, as core's Simulation does, refreshes it.
    fresh.apply_reform_set(_LargerPopulation)
    assert _value(path, 2030, fresh.parameters) == pytest.approx(before / 2, rel=1e-12)

    # A parameter edited behind the system's back leaves the series stale;
    # dataset extension refuses to use it.
    total = get_parameter(fresh.parameters, SOI_EMPLOYMENT)
    total.update(period="year:2030-01-01:1", value=total("2030-01-01") * 3)
    with pytest.raises(ValueError, match="out of date"):
        extend_single_year_dataset(_tiny_dataset(), end_year=2030, system=fresh)
    add_per_capita_uprating(fresh)
    extended = extend_single_year_dataset(_tiny_dataset(), end_year=2030, system=fresh)
    assert 2030 in extended.datasets


def test_dataset_extension_reads_the_per_capita_sibling():
    total = {"2024-01-01": 100.0, "2025-01-01": 110.0}
    sibling = {"2024-01-01": 50.0, "2025-01-01": 52.0}
    mock = MockSystem(
        variables={
            "employment_income": MockVariable("employment_income", SOI_EMPLOYMENT)
        },
        parameters=build_mock_parameters(
            {SOI_EMPLOYMENT: total, per_capita_path(SOI_EMPLOYMENT): sibling}
        ),
    )
    dataset = USSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "employment_income": [1_000.0]}),
        household=pd.DataFrame({"household_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        family=pd.DataFrame({"family_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        time_period=BASE_YEAR,
    )
    extended = extend_single_year_dataset(dataset, end_year=2025, system=mock)
    assert extended.datasets[2025].person["employment_income"][0] == pytest.approx(
        1_000.0 * 52.0 / 50.0
    )


def test_missing_per_capita_sibling_raises():
    parameters = build_mock_parameters(
        {SOI_EMPLOYMENT: {"2024-01-01": 100.0}}, per_capita_siblings=False
    )
    with pytest.raises(ValueError, match="national total"):
        _resolve_uprating_parameter(parameters, SOI_EMPLOYMENT)


class _StubVariable:
    def __init__(self, uprating):
        self.uprating = uprating


class _StubSystem:
    def __init__(self, uprating):
        self.variables = {"stub": _StubVariable(uprating)}
        self.parameters = None


def test_unclassified_calibration_path_is_rejected():
    with pytest.raises(ValueError, match="national-total family"):
        add_per_capita_uprating(_StubSystem("calibration.gov.aca.spending.state.AL"))


@pytest.mark.parametrize("path", [CMS_MOOP, CMS_ESI, CMS_DIRECT_PURCHASE, CMS_PART_B])
def test_per_person_rates_are_classified(path):
    """CMS per-capita and per-enrollee series are per-person rates: neither
    national totals to divide nor unclassified paths to reject."""
    assert not is_national_total_path(path)
    assert not _is_unclassified_calibration_path(path)


@pytest.mark.parametrize(
    "path, national_total",
    [
        # A marker in an ancestor segment does not make a total a rate.
        ("calibration.gov.cbo.per_enrollee_estimates.spending_total", True),
        ("calibration.gov.irs.soi.per_capita_tables.wages", True),
        ("calibration.gov.hhs.per_enrollee_estimates.spending_total", False),
        # In the last segment it does, wherever it falls in the name.
        ("calibration.gov.cbo.spending_per_enrollee", False),
        ("calibration.gov.hhs.medicare.per_capita_cost", False),
    ],
)
def test_only_the_last_segment_marks_a_per_person_rate(path, national_total):
    assert is_national_total_path(path) is national_total
    # Outside the national-total families, an ancestor marker leaves the path
    # unclassified, so the build rejects it instead of guessing.
    if path.startswith("calibration.gov.hhs.per_enrollee_estimates"):
        assert _is_unclassified_calibration_path(path)


def test_existing_per_capita_series_is_never_overwritten():
    """A series someone wrote by hand that happens to share the derived name
    must stop the build, not be replaced."""
    from policyengine_core.parameters import ParameterNode

    values = {"values": {"2024-01-01": 10.0}}
    tree = ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "cbo": {"spending": values, "spending_per_capita": values},
                    "census": {"populations": {"total": values}},
                }
            }
        },
    )
    with pytest.raises(ValueError, match="already exists"):
        _add_per_capita_parameter(tree, "calibration.gov.cbo.spending")


# Issue #9845: the series follow every reform route, and an undefined total
# leaves them undefined.

_EMPLOYMENT_2020 = {SOI_EMPLOYMENT: {"year:2020:1": 1}}


def _per_capita(parameters, year, path=SOI_EMPLOYMENT):
    return _value(per_capita_path(path), year, parameters)


def test_a_dict_reform_applied_to_a_built_system_rebuilds_the_series():
    built = system.derive_reform_system(_EMPLOYMENT_2020).parameters
    afterwards = system.derive_reform_system({})
    afterwards.apply_reform_set(_EMPLOYMENT_2020)
    expected = 1 / _value(POPULATION_PATH, 2020)
    assert _per_capita(built, 2020) == pytest.approx(expected, rel=1e-12)
    assert _per_capita(afterwards.parameters, 2020) == _per_capita(built, 2020)
    assert stale_per_capita_series(afterwards.parameters) == []
    assert stale_per_capita_series(system.parameters) == []


def test_a_household_simulation_reform_rebuilds_its_own_series():
    simulation = Simulation(situation={"people": {"you": {"age": {2025: 40}}}})
    before = _per_capita(system.parameters, 2020)
    simulation.apply_reform(_EMPLOYMENT_2020)
    assert _per_capita(simulation.tax_benefit_system.parameters, 2020) == (
        pytest.approx(1 / _value(POPULATION_PATH, 2020), rel=1e-12)
    )
    # The shared system it borrowed its tree from is untouched.
    assert _per_capita(system.parameters, 2020) == before


def test_a_simulation_with_a_branch_rebuilds_the_series_its_branch_adopts():
    """A branch shares its parent's policy, so the parent's reform detaches a
    private tree and the branch adopts it, which marks that tree shared. The
    series on it must still be rebuilt, for the parent and the branch."""
    simulation = Simulation(situation={"people": {"you": {"age": {2025: 40}}}})
    branch = simulation.get_branch("branch")
    before = _per_capita(system.parameters, 2020)
    simulation.apply_reform(_EMPLOYMENT_2020)
    expected = pytest.approx(1 / _value(POPULATION_PATH, 2020), rel=1e-12)
    assert simulation.tax_benefit_system.shares_parameters
    assert stale_per_capita_series(simulation.tax_benefit_system.parameters) == []
    assert _per_capita(simulation.tax_benefit_system.parameters, 2020) == expected
    assert _per_capita(branch.tax_benefit_system.parameters, 2020) == expected
    assert _per_capita(system.parameters, 2020) == before
    assert stale_per_capita_series(system.parameters) == []


def test_refreshing_a_borrowed_system_leaves_the_lenders_variables_alone():
    """A system that borrows another system's policy shares its variable
    objects; the refresh copies any input it points at a per-capita series."""

    class per_capita_probe_input(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Probe input uprated by a national total"
        uprating = SOI_EMPLOYMENT

    class AddsProbe(Reform):
        def apply(self):
            self.add_variable(per_capita_probe_input)
            self.parameters.get_child(SOI_EMPLOYMENT).update(
                period="year:2020:1", value=1
            )

    lender = AddsProbe(system)
    borrower = share_spm_policy(lender)
    assert refresh_stale_per_capita_series(borrower)
    assert lender.variables["per_capita_probe_input"].uprating == SOI_EMPLOYMENT
    assert borrower.variables["per_capita_probe_input"].uprating == (
        per_capita_path(SOI_EMPLOYMENT)
    )
    assert stale_per_capita_series(lender.parameters) == [
        per_capita_path(SOI_EMPLOYMENT)
    ]
    assert stale_per_capita_series(borrower.parameters) == []


INCOME_TAX_TOTAL = "calibration.gov.cbo.income_tax"


class per_capita_reform_input(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Reform input uprated by a national total"
    uprating = SOI_EMPLOYMENT


class income_tax_reform_input(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Reform input uprated by a total no other variable uprates by"
    uprating = INCOME_TAX_TOTAL


class DeclaresInput(Reform):
    def apply(self):
        # Core applies a reform more than once, so update (which adds a
        # variable that is not there yet) rather than add.
        self.update_variable(per_capita_reform_input)


class DeclaresBothInputs(Reform):
    def apply(self):
        self.update_variable(per_capita_reform_input)
        self.update_variable(income_tax_reform_input)


class DeclaresNothing(Reform):
    def apply(self):
        pass


def _growth_between(series, start, end):
    return series(f"{end}-01-01") / series(f"{start}-01-01")


def test_a_reform_declared_input_uprates_per_capita_on_every_entry_point():
    """A reform that declares an input uprated by a national total gets the
    total's per-capita series however it reaches a household simulation, as
    from the system build. Core applies the reform once more after the build,
    ``Simulation.apply_reform`` applies one that reads no parameter, and core
    builds a ``Reform`` instance without policyengine-us code; each had kept
    the total, which counts population growth that the dataset extension
    leaves out."""
    expected = per_capita_path(SOI_EMPLOYMENT)
    derived = system.derive_reform_system(DeclaresInput)
    assert derived.variables["per_capita_reform_input"].uprating == expected

    with_input = {"people": {"you": {"per_capita_reform_input": {2024: 100.0}}}}
    without_input = {"people": {"you": {}}}
    applied_later = Simulation(situation=without_input)
    applied_later.apply_reform(DeclaresInput)
    # A core ``Reform`` instance's class has no ``load_variable`` hook.
    instance_then_reform = Simulation(
        situation=without_input, tax_benefit_system=DeclaresNothing(system)
    )
    instance_then_reform.apply_reform(DeclaresInput)
    # Core builds the situation before it applies a reform to a supplied
    # system, so the reform's input is set afterwards.
    supplied_and_reform = Simulation(
        situation=without_input, tax_benefit_system=system, reform=DeclaresInput
    )
    policy = {
        "gov.irs.credits.ctc.amount.adult_dependent": {"2026-01-01.2100-12-31": 600}
    }
    simulations = {
        "reform=": Simulation(situation=with_input, reform=DeclaresInput),
        "reform= tuple": Simulation(
            situation=with_input, reform=(policy, DeclaresInput)
        ),
        "apply_reform": applied_later,
        "Reform instance, then apply_reform": instance_then_reform,
        "tax_benefit_system= and reform=": supplied_and_reform,
        "Reform instance": Simulation(
            situation=with_input, tax_benefit_system=DeclaresInput(system)
        ),
    }
    for simulation in (applied_later, instance_then_reform, supplied_and_reform):
        simulation.set_input("per_capita_reform_input", 2024, [100.0])
    for entry_point, simulation in simulations.items():
        variables = simulation.tax_benefit_system.variables
        assert variables["per_capita_reform_input"].uprating == expected, entry_point
        series = get_parameter(simulation.tax_benefit_system.parameters, expected)
        assert simulation.calculate("per_capita_reform_input", 2026)[0] == (
            pytest.approx(100.0 * _growth_between(series, 2024, 2026), rel=1e-6)
        ), entry_point
    # The simulation that applied the reform later still borrows the shared
    # instance's tree, and the shared instance has no such variable.
    assert applied_later.tax_benefit_system.shares_parameters
    assert "per_capita_reform_input" not in system.variables


def test_a_variable_only_reform_after_construction_writes_no_shared_tree():
    """A reform applied after construction that only declares inputs points
    them at the per-capita series the borrowed tree already holds. An input on
    a total with no series keeps the total, as before: building the series
    would mean copying a tree that a branch made earlier also reads, and the
    branch follows its parent onto a copy only while the parent applies a
    reform. Whichever of the two applies the reform, both still calculate."""
    assert _find(system.parameters, per_capita_path(INCOME_TAX_TOTAL)) is None
    for applier in ("parent", "branch"):
        parent = Simulation(situation={"people": {"you": {}}})
        branch = parent.get_branch("scenario")
        (parent if applier == "parent" else branch).apply_reform(DeclaresBothInputs)
        for simulation in (parent, branch):
            policy = simulation.tax_benefit_system
            assert policy.shares_parameters, applier
            assert policy.variables["per_capita_reform_input"].uprating == (
                per_capita_path(SOI_EMPLOYMENT)
            ), applier
            assert policy.variables["income_tax_reform_input"].uprating == (
                INCOME_TAX_TOTAL
            ), applier
            per_capita = get_parameter(
                policy.parameters, per_capita_path(SOI_EMPLOYMENT)
            )
            total = get_parameter(policy.parameters, INCOME_TAX_TOTAL)
            for name, series in (
                ("per_capita_reform_input", per_capita),
                ("income_tax_reform_input", total),
            ):
                simulation.set_input(name, 2024, [100.0])
                assert simulation.calculate(name, 2026)[0] == pytest.approx(
                    100.0 * _growth_between(series, 2024, 2026), rel=1e-6
                ), (applier, name)
    assert _find(system.parameters, per_capita_path(INCOME_TAX_TOTAL)) is None
    assert "income_tax_reform_input" not in system.variables


def _raise_soi_employment(parameters):
    parameters.get_child(SOI_EMPLOYMENT).update(
        start=instant("2026-01-01"),
        stop=instant("2100-12-31"),
        value=1.5 * _value(SOI_EMPLOYMENT, 2026),
    )
    return parameters


class RaisesSoiEmployment(Reform):
    def apply(self):
        self.modify_parameters(_raise_soi_employment)


def test_a_parameter_reform_after_construction_adds_no_series_a_sharer_lacks():
    """A branch shares its parent's variables but takes its own tree when it
    applies a parameter reform. Had that reform built a series for a total
    with none, it would have pointed the shared input at a series only the
    branch's tree holds, and the parent could no longer calculate it. After
    construction only the series a tree already holds are refreshed, through
    a dict reform or ``modify_parameters``, whichever simulation applies it."""
    dict_reform = {
        SOI_EMPLOYMENT: {"2026-01-01.2100-12-31": 1.5 * _value(SOI_EMPLOYMENT, 2026)}
    }
    for applier, parameter_reform in (
        ("branch", dict_reform),
        ("branch", RaisesSoiEmployment),
        ("parent", dict_reform),
    ):
        parent = Simulation(situation={"people": {"you": {}}})
        branch = parent.get_branch("scenario")
        actor = branch if applier == "branch" else parent
        actor.apply_reform(DeclaresBothInputs)
        actor.apply_reform(parameter_reform)
        for simulation in (parent, branch):
            policy = simulation.tax_benefit_system
            label = (applier, parameter_reform, simulation is parent)
            assert _find(policy.parameters, per_capita_path(INCOME_TAX_TOTAL)) is (
                None
            ), label
            assert policy.variables["income_tax_reform_input"].uprating == (
                INCOME_TAX_TOTAL
            ), label
            for name in ("income_tax_reform_input", "per_capita_reform_input"):
                simulation.set_input(name, 2024, [100.0])
                uprating = policy.variables[name].uprating
                series = get_parameter(policy.parameters, uprating)
                assert simulation.calculate(name, 2026)[0] == pytest.approx(
                    100.0 * _growth_between(series, 2024, 2026), rel=1e-6
                ), (label, name)


def test_a_supplied_instance_that_declares_inputs_is_retargeted_at_construction():
    """Core builds a ``Reform`` instance without policyengine-us code. Its
    inputs on a total the tree has a series for are pointed at it on the
    borrowed tree; one on a total with no series gets a series on a private
    copy, before any branch can share the system. The instance keeps its
    own variables and tree."""
    current = DeclaresInput(system)
    borrower = share_spm_policy(current)
    assert refresh_stale_per_capita_series(borrower) is False
    assert borrower.shares_parameters
    assert borrower.variables["per_capita_reform_input"].uprating == (
        per_capita_path(SOI_EMPLOYMENT)
    )
    assert current.variables["per_capita_reform_input"].uprating == SOI_EMPLOYMENT

    missing = DeclaresBothInputs(system)
    borrower = share_spm_policy(missing)
    assert refresh_stale_per_capita_series(borrower) is True
    assert not borrower.shares_parameters
    expected = per_capita_path(INCOME_TAX_TOTAL)
    assert borrower.variables["income_tax_reform_input"].uprating == expected
    series = get_parameter(borrower.parameters, expected)
    for year in (2024, 2026):
        assert series(f"{year}-01-01") == pytest.approx(
            _value(INCOME_TAX_TOTAL, year) / _value(POPULATION_PATH, year), rel=1e-12
        )
    assert missing.variables["income_tax_reform_input"].uprating == INCOME_TAX_TOTAL
    assert _find(missing.parameters, expected) is None

    # A policyengine-us system can hold one too: its input loaded when the
    # tree had no series for the total.
    lender = share_spm_policy(system)
    lender.update_variable(income_tax_reform_input)
    assert lender.variables["income_tax_reform_input"].uprating == INCOME_TAX_TOTAL
    borrower = share_spm_policy(lender)
    assert refresh_stale_per_capita_series(borrower) is True
    assert borrower.variables["income_tax_reform_input"].uprating == expected
    assert _find(borrower.parameters, expected) is not None
    assert lender.variables["income_tax_reform_input"].uprating == INCOME_TAX_TOTAL
    assert _find(lender.parameters, expected) is None


class _StubInput:
    def __init__(self, uprating):
        self.uprating = uprating

    def is_input_variable(self):
        return True


SPENDING_TOTAL = "calibration.gov.cbo.spending"


def _spending_tree():
    from policyengine_core.parameters import ParameterNode

    return ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "cbo": {
                        "spending": {
                            "values": {"2024-01-01": 100.0, "2026-01-01": 132.0}
                        },
                        "other_spending": {"values": {"2024-01-01": 50.0}},
                    },
                    "census": {
                        "populations": {
                            "total": {
                                "values": {"2024-01-01": 10.0, "2026-01-01": 12.0}
                            }
                        }
                    },
                }
            }
        },
    )


def test_a_refresh_puts_back_a_series_an_input_reads_and_adds_no_other():
    """A reform can leave a tree without a series an input already reads.
    The refresh after it puts that series back; it still adds none for a
    total no input reads through a series."""
    from types import SimpleNamespace

    other = "calibration.gov.cbo.other_spending"
    tree = _spending_tree()
    policy = SimpleNamespace(
        parameters=tree,
        variables={
            "reads_the_series": _StubInput(per_capita_path(SPENDING_TOTAL)),
            "on_the_same_total": _StubInput(SPENDING_TOTAL),
            "on_another_total": _StubInput(other),
        },
    )
    assert add_per_capita_uprating(policy, add_missing=False) is True
    series = tree.get_child(per_capita_path(SPENDING_TOTAL))
    assert series.metadata[DERIVED_FROM] == SPENDING_TOTAL
    assert series("2024-01-01") == pytest.approx(10.0)
    assert series("2026-01-01") == pytest.approx(11.0)
    for name in ("reads_the_series", "on_the_same_total"):
        assert policy.variables[name].uprating == per_capita_path(SPENDING_TOTAL)
    assert _find(tree, per_capita_path(other)) is None
    assert policy.variables["on_another_total"].uprating == other
    assert add_per_capita_uprating(policy, add_missing=False) is False


def test_the_construction_check_puts_back_a_series_a_supplied_input_reads(
    monkeypatch,
):
    """A supplied system's input can read a series its tree lacks: core
    applies a ``reform=`` passed with a core ``Reform`` instance after the
    construction check first runs, and core's ``Reform.modify_parameters``
    installs a copy of the instance's baseline tree. The check puts the
    series back."""
    from types import SimpleNamespace

    economic_assumptions = importlib.import_module(
        "policyengine_us.data.economic_assumptions"
    )
    # The stub tree holds none of the totals the dataset overrides name.
    monkeypatch.setattr(economic_assumptions, "MICRODATA_UPRATING_OVERRIDES", {})
    tree = _spending_tree()
    policy = SimpleNamespace(
        _per_capita_uprating_built=True,
        _parameters_at_instant_cache={},
        parameters=tree,
        variables={"reads_the_series": _StubInput(per_capita_path(SPENDING_TOTAL))},
    )
    assert refresh_stale_per_capita_series(policy) is True
    series = tree.get_child(per_capita_path(SPENDING_TOTAL))
    assert series("2026-01-01") == pytest.approx(11.0)
    assert refresh_stale_per_capita_series(policy) is False


class KeepsParametersThroughCore(Reform):
    def apply(self):
        self.modify_parameters(lambda parameters: parameters)


def test_a_core_tree_replacement_keeps_the_series_a_supplied_input_reads():
    """Construction builds a supplied core ``Reform`` instance's missing
    series on a private copy and points its input at it. A later reform
    that reaches core's ``Reform.modify_parameters`` installs a copy of the
    instance's baseline tree, which lacks that series; the refresh after the
    reform puts it back, so the simulation and its parent both still uprate
    the input per capita."""
    instance = DeclaresBothInputs(system)
    expected = per_capita_path(INCOME_TAX_TOTAL)
    parent = Simulation(situation={"people": {"you": {}}}, tax_benefit_system=instance)
    branch = parent.get_branch("scenario")
    branch.apply_reform(KeepsParametersThroughCore)
    for simulation in (parent, branch):
        policy = simulation.tax_benefit_system
        label = "parent" if simulation is parent else "branch"
        assert policy.variables["income_tax_reform_input"].uprating == expected, label
        series = get_parameter(policy.parameters, expected)
        simulation.set_input("income_tax_reform_input", 2024, [100.0])
        assert simulation.calculate("income_tax_reform_input", 2026)[0] == (
            pytest.approx(100.0 * _growth_between(series, 2024, 2026), rel=1e-6)
        ), label
    assert _find(instance.parameters, expected) is None
    assert instance.variables["income_tax_reform_input"].uprating == INCOME_TAX_TOTAL
    assert _find(system.parameters, expected) is None


def test_construction_and_a_reform_after_it_scan_no_variables(monkeypatch):
    """A reform's inputs are pointed at the per-capita series as they load,
    so no household construction (which re-applies the structural reform)
    and no reform applied after it on the shared tree reads every variable's
    uprating: that scan costs about as much as the construction. A supplied
    system is scanned once, since its inputs may have loaded where no hook
    or no series was."""
    tools_module = importlib.import_module("policyengine_us.tools.per_capita_uprating")
    system_module = importlib.import_module("policyengine_us.system")
    real = tools_module.total_uprated_inputs
    scans = []

    def counted(variables):
        scans.append(len(variables))
        return real(variables)

    monkeypatch.setattr(tools_module, "total_uprated_inputs", counted)
    monkeypatch.setattr(system_module, "total_uprated_inputs", counted)
    situation = {"people": {"you": {"age": {2026: 40}}}}
    simulation = Simulation(situation=situation)
    simulation.apply_reform(DeclaresNothing)
    simulation.apply_reform(DeclaresBothInputs)
    assert scans == []
    assert simulation.tax_benefit_system.variables[
        "per_capita_reform_input"
    ].uprating == per_capita_path(SOI_EMPLOYMENT)
    Simulation(situation=situation, tax_benefit_system=system)
    assert len(scans) == 1


def test_a_branch_reads_the_rebuilt_series_through_the_shared_cache():
    """A branch that follows its parent onto a reformed tree shares the
    parent's at-instant cache. A reform that reads that cache before the
    series are rebuilt fills it with the old series, so the rebuild empties
    the shared cache rather than give the parent a new one."""
    path = "calibration.gov.irs.soi.social_security"
    raised = _value(path, 2026) * 1.5

    class ReadsThenUpdates(Reform):
        def apply(self):
            self.parameters.get_child(path).update(
                start=instant("2026-01-01"), stop=instant("2100-12-31"), value=raised
            )
            self.get_parameters_at_instant("2027-01-01")

    parent = Simulation(situation={"people": {"you": {}}})
    branch = parent.get_branch("scenario")
    parent.apply_reform(ReadsThenUpdates)
    expected = raised / _value(POPULATION_PATH, 2027)
    for simulation in (parent, branch):
        at = simulation.tax_benefit_system.get_parameters_at_instant("2027-01-01")
        assert at.calibration.gov.irs.soi.social_security_per_capita == (
            pytest.approx(expected, rel=1e-12)
        )


def test_modify_parameters_copies_a_borrowed_input_before_retargeting_it():
    """``modify_parameters`` refreshes the series and points inputs at them.
    A system that borrows another's policy shares its variable objects, so
    it copies each input first and the lender's input keeps its uprating.
    The lender's input here was bound without ``load_variable``, which would
    have pointed it at the series already. An input on a total with no
    series keeps the total: after construction no series is added."""
    lender = share_spm_policy(system)
    lender.update_variable(income_tax_reform_input)
    original = per_capita_reform_input(baseline_variable=None)
    lender.variables["per_capita_reform_input"] = original
    assert original.uprating == SOI_EMPLOYMENT
    borrower = share_spm_policy(lender)
    assert borrower.variables["per_capita_reform_input"] is original
    borrower.modify_parameters(lambda parameters: parameters)
    assert lender.variables["per_capita_reform_input"] is original
    assert original.uprating == SOI_EMPLOYMENT
    assert borrower.variables["per_capita_reform_input"].uprating == (
        per_capita_path(SOI_EMPLOYMENT)
    )
    assert borrower.variables["income_tax_reform_input"].uprating == (INCOME_TAX_TOTAL)
    assert _find(borrower.parameters, per_capita_path(INCOME_TAX_TOTAL)) is None


def test_a_series_no_variable_reads_any_more_still_follows_its_total():
    """A reform can replace the only input that uprates by a total, leaving
    its derived series in the tree. A formula can still read the series, so
    a later reform to the total rebuilds it too."""
    series_path = per_capita_path(INCOME_TAX_TOTAL)
    derived = system.derive_reform_system(DeclaresBothInputs)
    assert _find(derived.parameters, series_path) is not None

    class income_tax_reform_input(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Reform input with no uprating"

    derived.replace_variable(income_tax_reform_input)
    assert derived.variables["income_tax_reform_input"].uprating is None
    raised = 1.5 * _value(INCOME_TAX_TOTAL, 2026)

    def raise_income_tax(parameters):
        parameters.get_child(INCOME_TAX_TOTAL).update(
            start=instant("2026-01-01"), stop=instant("2100-12-31"), value=raised
        )
        return parameters

    derived.modify_parameters(raise_income_tax)
    assert stale_per_capita_series(derived.parameters) == []
    assert get_parameter(derived.parameters, series_path)("2027-01-01") == (
        pytest.approx(raised / _value(POPULATION_PATH, 2027), rel=1e-12)
    )


def test_a_series_whose_total_changed_only_its_label_is_stale():
    """The staleness check and the refresh share one test of a current
    series: its values, unit and label. A supplied core instance that only
    relabels a total gets the series rebuilt rather than reported current."""
    instance = Reform.from_dict({}, country_id="us")(system)
    total = instance.parameters.get_child(SOI_EMPLOYMENT)
    total.metadata = {**total.metadata, "label": "Renamed employment income"}
    series_path = per_capita_path(SOI_EMPLOYMENT)
    assert stale_per_capita_series(instance.parameters) == [series_path]
    assert system.parameters.get_child(SOI_EMPLOYMENT).metadata["label"] != (
        "Renamed employment income"
    )
    policy = share_spm_policy(instance)
    assert refresh_stale_per_capita_series(policy) is True
    assert policy.parameters.get_child(series_path).metadata["label"] == (
        "Renamed employment income per capita"
    )
    assert stale_per_capita_series(policy.parameters) == []


def test_a_reform_that_writes_a_derived_series_raises_on_every_path():
    """The derived series are rebuilt from their totals after every reform,
    so a value a reform writes to one would be replaced without notice.
    Construction already fails on one (the series is absent while reforms
    apply); after construction, a supplied ``Reform`` instance and
    ``modify_parameters`` raise too, and the shared tree keeps its series."""
    series_path = per_capita_path(SOI_EMPLOYMENT)
    direct = {series_path: {"2026-01-01.2100-12-31": 1.0}}
    default = _value(series_path, 2027)
    with pytest.raises(ValueError, match="Reform the national total"):
        Simulation(situation={"people": {"you": {}}}).apply_reform(direct)
    with pytest.raises(ValueError, match="Reform the national total"):
        Simulation(
            situation={"people": {"you": {}}},
            tax_benefit_system=Reform.from_dict(direct, country_id="us")(system),
        )

    def write_series(parameters):
        parameters.get_child(series_path).update(
            start=instant("2026-01-01"), stop=instant("2100-12-31"), value=1.0
        )
        return parameters

    with pytest.raises(ValueError, match="Reform the national total"):
        share_spm_policy(system).modify_parameters(write_series)
    assert _value(series_path, 2027) == default


def test_the_irmaa_lookback_refuses_an_undefined_deflator():
    """Ending the AGI total with None leaves its per-capita series undefined;
    the lookback deflates by that series, so it refuses rather than use the
    series' first value."""
    agi = "calibration.gov.cbo.income_by_source.adjusted_gross_income"
    situation = {
        "people": {"p": {"age": {2031: 70}, "employment_income": {2031: 300_000}}},
        "households": {"h": {"members": ["p"], "state_name": {2031: "TX"}}},
    }
    simulation = Simulation(
        situation=situation,
        reform=Reform.from_dict({agi: {"2031-01-01": None}}, country_id="us"),
    )
    with pytest.raises(ValueError, match="undefined at 2031-01-01"):
        simulation.calculate("medicare_irmaa_magi_two_years_prior", 2031)


def test_a_core_reform_instance_is_reported_stale():
    """Core builds ``Reform(system)`` without running policyengine-us code.
    ``Microsimulation`` rebuilds such a system's series on a private copy;
    ``stale_per_capita_series`` names them for any other caller."""
    instance = Reform.from_dict(_EMPLOYMENT_2020, country_id="us")(system)
    assert stale_per_capita_series(instance.parameters) == [
        per_capita_path(SOI_EMPLOYMENT)
    ]


def test_a_reform_that_changes_no_total_keeps_every_series_node():
    policy = {
        "gov.usda.snap.categorical_eligibility": {"2026-01-01.2100-12-31": ["ssi"]}
    }
    reformed = system.derive_reform_system(policy)
    series = derived_per_capita_series(reformed.parameters)
    reformed.apply_reform_set(policy)
    assert add_per_capita_uprating(reformed) is False
    after = derived_per_capita_series(reformed.parameters)
    assert all(after[path] is node for path, node in series.items())


def test_an_undefined_total_leaves_the_series_undefined():
    reformed = system.derive_reform_system({SOI_EMPLOYMENT: {"year:2020:1": None}})
    parameters = reformed.parameters
    assert _value(SOI_EMPLOYMENT, 2020, parameters) is None
    assert _per_capita(parameters, 2020) is None
    for year in (2019, 2021):
        assert _per_capita(parameters, year) == _per_capita(system.parameters, year)
    assert stale_per_capita_series(parameters) == []


def test_extension_refuses_an_undefined_uprating_series():
    reformed = system.derive_reform_system({SOI_EMPLOYMENT: {"year:2026:1": None}})
    dataset = USSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "employment_income": [1_000.0]}),
        household=pd.DataFrame({"household_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        time_period=BASE_YEAR,
    )
    with pytest.raises(ValueError, match="employment_income from 2025 to 2026"):
        extend_single_year_dataset(dataset, end_year=2027, system=reformed)
    extended = extend_single_year_dataset(dataset, end_year=2025, system=reformed)
    assert 2025 in extended.datasets


def test_a_zero_or_undefined_population_leaves_the_series_undefined():
    from policyengine_core.parameters import ParameterNode

    tree = ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "cbo": {
                        "spending": {
                            "values": {
                                "2024-01-01": 100.0,
                                "2025-01-01": 110.0,
                                "2026-01-01": 120.0,
                            }
                        }
                    },
                    "census": {
                        "populations": {
                            "total": {
                                "values": {
                                    "2024-01-01": 10.0,
                                    "2025-01-01": 0.0,
                                    "2026-01-01": None,
                                }
                            }
                        }
                    },
                }
            }
        },
    )
    path = "calibration.gov.cbo.spending"
    _add_per_capita_parameter(tree, path)
    series = tree.get_child(per_capita_path(path))
    assert series("2024-01-01") == 10.0
    assert series("2025-01-01") is None
    assert series("2026-01-01") is None
    check_per_capita_series_is_current(tree, path, "2025-01-01")
    # A series still holding a value where its total over population is
    # undefined is out of date.
    series.update(period="year:2025:1", value=11.0)
    with pytest.raises(ValueError, match="out of date"):
        check_per_capita_series_is_current(tree, path, "2025-01-01")


def test_the_check_compares_a_series_after_its_total_ends_at_the_last_value():
    """After the total's last value the series holds the value it had there,
    so the check compares a later period with that value, and still fails
    when the series no longer matches it."""
    from policyengine_core.parameters import ParameterNode

    def tree_with(total_values):
        return ParameterNode(
            "",
            data={
                "calibration": {
                    "gov": {
                        "cbo": {"spending": {"values": total_values}},
                        "census": {
                            "populations": {
                                "total": {
                                    "values": {
                                        "2024-01-01": 10.0,
                                        "2026-01-01": 20.0,
                                        "2028-01-01": 40.0,
                                    }
                                }
                            }
                        },
                    }
                }
            },
        )

    path = "calibration.gov.cbo.spending"
    tree = tree_with({"2024-01-01": 100.0, "2026-01-01": 300.0})
    _add_per_capita_parameter(tree, path)
    series = tree.get_child(per_capita_path(path))
    # Held at 300 / 20, not 300 / 40, after the total's last value.
    assert series("2030-01-01") == 15.0
    check_per_capita_series_is_current(tree, path, "2030-01-01")
    # The total changes from its last instant on, behind the system's back.
    tree.get_child(path).update(start=instant("2026-01-01"), value=600.0)
    with pytest.raises(ValueError, match="out of date at 2030-01-01"):
        check_per_capita_series_is_current(tree, path, "2030-01-01")


def test_the_extension_preview_is_bound_to_no_simulation(monkeypatch):
    """The copy that ages a supplied system's data under a reform is bound to
    no simulation, as a system built with ``reform=`` is while it applies the
    reform. A binding the caller's system carries would hand the reform
    another simulation."""
    system_module = importlib.import_module("policyengine_us.system")
    # A shallow copy stands in for the full clone, and no structural reform
    # runs, so the test copies no parameter tree.
    monkeypatch.setattr(
        system_module,
        "clone_spm_system",
        lambda policy, copy_receipts=True: copy.copy(policy),
    )
    monkeypatch.setattr(
        system_module, "create_structural_reforms_from_parameters", lambda *_: None
    )
    seen = []

    class RecordsItsSimulation(Reform):
        def apply(self):
            seen.append(getattr(self, "simulation", None))

    lender = share_spm_policy(system)
    lender.simulation = bound = object()
    dataset_extension_system(lender, RecordsItsSimulation, True, "2024-01-01")
    assert seen == [None]
    assert lender.simulation is bound


# ---------------------------------------------------------------------------
# Writes to a derived series
# ---------------------------------------------------------------------------

SOI_SOCIAL_SECURITY = "calibration.gov.irs.soi.social_security"


class AssignsSocialSecuritySeries(Reform):
    """Writes a derived series without ``Parameter.update``, so nothing is
    marked modified."""

    def apply(self):
        series = self.parameters.get_child(per_capita_path(SOI_SOCIAL_SECURITY))
        series.values_list[0].value = 1.0


def _history(simulation, path):
    tree = simulation.tax_benefit_system.__dict__["shared_parameters"]
    return [
        (entry.instant_str, entry.value)
        for entry in get_parameter(tree, path).values_list
    ]


def test_a_refused_reform_reaches_neither_the_simulation_nor_its_branch():
    """A reform that writes a derived series is refused before the simulation
    or a branch sharing its tree takes the result. Both keep the tree they
    shared, still calculate, and follow a valid reform afterwards. A
    dictionary is refused by key, alone or in a tuple, before any of the
    reform applies; a reform that assigns a value is found by comparison,
    and a tuple whose valid first member applied before it is undone whole."""
    series = per_capita_path(SOI_SOCIAL_SECURITY)
    unrelated = "gov.ssa.uprating"
    parent = Simulation(situation={"people": {"you": {"age": {2026: 70}}}})
    branch = parent.get_branch("scenario")
    tree = parent.tax_benefit_system.__dict__["shared_parameters"]
    expected = {path: _history(parent, path) for path in (series, unrelated)}
    for refused in (
        {series: {"2026-01-01": 1.0}},
        ({unrelated: {"2026-01-01": 500.0}}, {series: {"2026-01-01": 1.0}}),
        AssignsSocialSecuritySeries,
        ({unrelated: {"2026-01-01": 500.0}}, AssignsSocialSecuritySeries),
    ):
        with pytest.raises(ValueError, match="Reform the national total"):
            parent.apply_reform(refused)
        for simulation in (parent, branch):
            assert simulation.tax_benefit_system.__dict__["shared_parameters"] is tree
            for path, values in expected.items():
                assert _history(simulation, path) == values, (refused, path)
            assert simulation.calculate("age", 2026)[0] == 70
        # A refused reform's private copy is garbage; free it before the next.
        gc.collect()
    parent.apply_reform({unrelated: {"2026-01-01": 500.0}})
    for simulation in (parent, branch):
        at = simulation.tax_benefit_system.get_parameters_at_instant("2027-01-01")
        assert at.gov.ssa.uprating == 500.0


@pytest.mark.parametrize("modifier", ["assignment", "dictionary"])
def test_modify_parameters_refuses_a_write_to_a_series_and_puts_it_back(modifier):
    """An assignment to ``values_list`` marks nothing modified, so the series
    are compared instead, and the policy keeps the series it had. A dictionary
    that names a series is refused by key before it sets anything, so the
    total it also names keeps its values too, though the policy owns the tree
    ``modify_parameters`` copied."""
    series_path = per_capita_path(SOI_EMPLOYMENT)

    def history(parameters, path=series_path):
        node = get_parameter(parameters, path)
        return [(entry.instant_str, entry.value) for entry in node.values_list]

    expected = history(system.parameters)
    total = history(system.parameters, SOI_EMPLOYMENT)

    def assign(parameters):
        get_parameter(parameters, series_path).values_list[0].value = 1.0
        return parameters

    if modifier == "assignment":
        reform = assign
    else:
        reform = {
            SOI_EMPLOYMENT: {"2026-01-01": 1.0},
            series_path: {"2026-01-01": 1.0},
        }
    policy = share_spm_policy(system)
    with pytest.raises(ValueError, match="Reform the national total"):
        policy.modify_parameters(reform)
    assert history(policy.parameters) == expected
    assert history(policy.parameters, SOI_EMPLOYMENT) == total
    assert history(system.parameters) == expected


def test_modify_parameters_inside_a_reform_leaves_an_earlier_write_for_the_check():
    """A ``modify_parameters`` inside a reform leaves the series to the
    rebuild after the whole reform, so an assignment the reform made before
    it is still there when the check around the reform compares, and the
    reform is refused rather than having its write rebuilt away."""
    series_path = per_capita_path(SOI_EMPLOYMENT)

    def history(parameters):
        node = get_parameter(parameters, series_path)
        return [(entry.instant_str, entry.value) for entry in node.values_list]

    expected = history(system.parameters)
    policy = share_spm_policy(system)
    shared = policy.__dict__["shared_parameters"]

    def reform():
        get_parameter(policy.parameters, series_path).values_list[0].value = 1.0
        policy.modify_parameters({"gov.ssa.uprating": {"2027-01-01": 600.0}})

    with policy.detaching_parameters():
        with pytest.raises(ValueError, match="Reform the national total"):
            apply_refusing_series_writes(policy, None, reform)
    assert policy.__dict__["shared_parameters"] is shared
    assert history(policy.parameters) == expected
    assert history(system.parameters) == expected
    assert _open_series_checks(policy) == 0


def _set_agi(parameters):
    parameters.get_child(CBO_AGI).update(start=instant("2027-01-01"), value=3e13)
    return parameters


def _set_population(parameters):
    parameters.get_child(POPULATION_PATH).update(start=instant("2027-01-01"), value=4e8)
    return parameters


class _AgiByModifierThenPopulation(Reform):
    def apply(self):
        self.modify_parameters(_set_agi)
        _set_population(self.parameters)


class _AgiThenPopulationByModifier(Reform):
    def apply(self):
        _set_agi(self.parameters)
        self.modify_parameters(_set_population)


@pytest.mark.parametrize(
    "path, reform",
    [
        ("applied_after", _AgiByModifierThenPopulation),
        ("applied_after", _AgiThenPopulationByModifier),
        ("supplied_system", _AgiByModifierThenPopulation),
        ("constructor", _AgiByModifierThenPopulation),
    ],
)
def test_a_reform_setting_a_total_and_the_population_is_not_refused(path, reform):
    """A ``modify_parameters`` inside a reform leaves the series to the
    rebuild after the whole reform, so a total or population the reform sets
    before or after it never looks like a write to a series, and the series
    end at the new total over the new population on every path."""
    situation = {"people": {"you": {"age": {2026: 70}}}}
    if path == "applied_after":
        simulation = Simulation(situation=situation)
        simulation.apply_reform(reform)
    elif path == "constructor":
        simulation = Simulation(situation=situation, reform=reform)
    else:
        simulation = Simulation(
            situation=situation, tax_benefit_system=system, reform=reform
        )
    parameters = simulation.tax_benefit_system.parameters
    assert _value(per_capita_path(CBO_AGI), 2027, parameters) == pytest.approx(
        3e13 / 4e8, rel=1e-12
    )
    gc.collect()


STANDARD_DEDUCTION = "gov.irs.deductions.standard.amount.SINGLE"


class _MarksOneSeriesThenNamesAnother(Reform):
    """Updates one series, then hands ``modify_parameters`` a dictionary that
    names another, which is refused by key."""

    def apply(self):
        self.parameters.get_child(per_capita_path(SOI_SOCIAL_SECURITY)).update(
            start=instant("2026-01-01"), value=1.0
        )
        self.modify_parameters({per_capita_path(SOI_EMPLOYMENT): {"2026-01-01": 1.0}})


class _AssignsSeriesThenModifies(Reform):
    """Assigns a series, then makes a valid change through
    ``modify_parameters``, which must not rebuild the series over the
    assignment."""

    def apply(self):
        AssignsSocialSecuritySeries.apply(self)
        self.modify_parameters({"gov.ssa.uprating": {"2027-01-01": 600.0}})


class _DoublesTotalThenAssignsSeries(Reform):
    def apply(self):
        total = self.parameters.get_child(SOI_EMPLOYMENT)
        total.update(start=instant("2026-01-01"), value=2 * total("2026-01-01"))
        AssignsSocialSecuritySeries.apply(self)


def _deduction_and_series(parameters):
    parameters.get_child(STANDARD_DEDUCTION).update(
        start=instant("2026-01-01"), value=1.0
    )
    parameters.get_child(per_capita_path(SOI_SOCIAL_SECURITY)).values_list[
        0
    ].value = 1.0
    return parameters


class _DeductionAndSeries(Reform):
    def apply(self):
        self.modify_parameters(_deduction_and_series)


def _double_social_security(parameters):
    total = parameters.get_child(SOI_SOCIAL_SECURITY)
    total.update(start=instant("2026-01-01"), value=2 * total("2026-01-01"))
    return parameters


class _DoublesTotalThenFails(Reform):
    def apply(self):
        self.modify_parameters(_double_social_security)
        raise RuntimeError("fails after a valid change")


def test_a_refused_reform_on_a_tree_the_simulation_owns_leaves_no_series_written():
    """A simulation that owns its tree keeps a refused reform's other
    parameter changes. Every series the reform wrote is put back, including
    one an inner refusal did not name, none stays marked, and each series is
    rebuilt from the totals the tree keeps. The simulation drops results it
    computed before the reform, so it calculates under the changes it keeps,
    and it takes a valid reform afterwards."""
    simulation = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    simulation.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    series = per_capita_path(SOI_SOCIAL_SECURITY)

    def parameters():
        return simulation.tax_benefit_system.parameters

    assert not tree_is_shared(parameters())
    expected = [
        (e.instant_str, e.value) for e in parameters().get_child(series).values_list
    ]
    employment = _value(SOI_EMPLOYMENT, 2026, parameters())
    deduction = simulation.calculate("basic_standard_deduction", 2026)[0]
    assert deduction != 1.0
    for refused in (
        _MarksOneSeriesThenNamesAnother,
        _AssignsSeriesThenModifies,
        _DoublesTotalThenAssignsSeries,
        _DeductionAndSeries,
    ):
        with pytest.raises(ValueError, match="Reform the national total"):
            simulation.apply_reform(refused)
        node = parameters().get_child(series)
        assert [(e.instant_str, e.value) for e in node.values_list] == expected, refused
        assert not node.modified, refused
        for total in (SOI_SOCIAL_SECURITY, SOI_EMPLOYMENT):
            check_per_capita_series_is_current(parameters(), total, "2027-01-01")
    assert _value("gov.ssa.uprating", 2027, parameters()) == 600.0
    assert _value(SOI_EMPLOYMENT, 2027, parameters()) == 2 * employment
    assert simulation.calculate("basic_standard_deduction", 2026)[0] == 1.0
    # A reform that fails for another reason after changing a total keeps the
    # change, as core leaves it, and the total's series follows it.
    with pytest.raises(RuntimeError, match="after a valid change"):
        simulation.apply_reform(_DoublesTotalThenFails)
    check_per_capita_series_is_current(parameters(), SOI_SOCIAL_SECURITY, "2027-01-01")
    simulation.apply_reform({"gov.ssa.uprating": {"2028-01-01": 700.0}})
    assert _value("gov.ssa.uprating", 2028, parameters()) == 700.0


AGI_AT = "2027-01-01"


class _SetSsaIndexFromAgiPerCapita(Reform):
    """Sets an absolute 2027 COLA index from 2027 AGI per capita."""

    def apply(self):
        per_capita = self.parameters.get_child(per_capita_path(CBO_AGI))(AGI_AT)
        self.parameters.gov.ssa.uprating.update(
            start=instant(AGI_AT), value=per_capita / 100
        )


class _DoubleAgiThenSetSsaIndex(Reform):
    """One reform that moves the AGI total, then reads its per-capita series."""

    def apply(self):
        self.parameters.get_child(CBO_AGI).update(
            start=instant(AGI_AT), value=2 * _value(CBO_AGI, 2027)
        )
        _SetSsaIndexFromAgiPerCapita.apply(self)


@pytest.mark.parametrize(
    "reform",
    [
        pytest.param(
            lambda: (
                {CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}},
                _SetSsaIndexFromAgiPerCapita,
            ),
            id="tuple",
        ),
        pytest.param(lambda: _DoubleAgiThenSetSsaIndex, id="one reform"),
    ],
)
def test_construction_reads_the_series_a_reform_moved(reform):
    """Core applies a reform once more after a simulation loads its data and
    rebuilds the series after each reform. Construction rebuilds them too, so
    the system that ages the data holds what that application gives."""
    reformed = system.derive_reform_system(reform())
    expected = 2 * _value(CBO_AGI, 2027) / _value(POPULATION_PATH, 2027)
    assert _value(per_capita_path(CBO_AGI), 2027, reformed.parameters) == (
        pytest.approx(expected, rel=1e-12)
    )
    assert _value("gov.ssa.uprating", 2027, reformed.parameters) == (
        pytest.approx(expected / 100, rel=1e-12)
    )


TOY_TOTAL = "calibration.gov.cbo.toy_total"
TOY_SERIES = per_capita_path(TOY_TOTAL)
TOY_OTHER = "calibration.gov.cbo.toy_other"
TOY_OTHER_SERIES = per_capita_path(TOY_OTHER)


def _toy_tree():
    from policyengine_core.parameters import ParameterNode

    tree = ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "cbo": {
                        "toy_total": {
                            "values": {"2024-01-01": 100.0, "2025-01-01": 110.0}
                        },
                        "toy_other": {
                            "values": {"2024-01-01": 50.0, "2025-01-01": 55.0}
                        },
                    },
                    "census": {
                        "populations": {
                            "total": {
                                "values": {"2024-01-01": 10.0, "2025-01-01": 11.0}
                            }
                        }
                    },
                }
            }
        },
    )
    _add_per_capita_parameter(tree, TOY_TOTAL)
    _add_per_capita_parameter(tree, TOY_OTHER)
    return tree


def _toy_history(tree, path=TOY_SERIES):
    return [(e.instant_str, e.value) for e in _find(tree, path).values_list]


class _ToyPolicy:
    def __init__(self, tree):
        self.parameters = tree
        self._parameters_at_instant_cache = {}


def test_a_write_is_a_series_changed_away_from_its_total():
    tree = _toy_tree()
    before = per_capita_series_state(tree)
    _find(tree, TOY_TOTAL).update(start=instant("2025-01-01"), value=330.0)
    _find(tree, POPULATION_PATH).update(start=instant("2025-01-01"), value=22.0)
    assert written_per_capita_series(tree, before) == {}
    # A series rebuilt from the changed total differs from ``before`` (10 in
    # 2025) but holds its total over population (330 over 22).
    _add_per_capita_parameter(tree, TOY_TOTAL, keep_unchanged=True)
    assert _find(tree, TOY_SERIES)("2025-01-01") == 15.0
    assert written_per_capita_series(tree, before) == {}
    # ``values_list[0]`` is the latest entry, 2025's.
    _find(tree, TOY_SERIES).values_list[0].value = 1.0
    assert written_per_capita_series(tree, before) == {TOY_SERIES: TOY_TOTAL}
    _find(tree, TOY_SERIES).values_list[0].value = 15.0
    assert written_per_capita_series(tree, before) == {}


def test_a_reform_dictionary_naming_a_series_is_refused_by_key():
    tree = _toy_tree()
    refuse_series_keys(tree, ({TOY_TOTAL: {"2025-01-01": 1.0}}, None))
    for reform in (
        {TOY_SERIES: {"2025-01-01": 1.0}},
        ({TOY_TOTAL: {"2025-01-01": 1.0}}, ({TOY_SERIES: {"2025-01-01": 1.0}},)),
        Reform.from_dict({TOY_SERIES: {"2025-01-01": 1.0}}),
    ):
        with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
            refuse_series_keys(tree, reform)


def test_a_refused_write_to_a_tree_the_policy_owns_is_put_back():
    """The written series is put back; the reform's change to another total
    stays, and that total's series is rebuilt to follow it."""
    tree = _toy_tree()
    expected = _toy_history(tree)
    policy = _ToyPolicy(tree)

    def assign():
        _find(policy.parameters, TOY_OTHER).update(
            start=instant("2025-01-01"), value=110.0
        )
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, assign)
    assert _toy_history(tree) == expected
    assert _find(tree, TOY_OTHER)("2025-01-01") == 110.0
    assert _find(tree, TOY_OTHER_SERIES)("2025-01-01") == 110.0 / 11.0


def test_a_modifier_returning_another_tree_is_checked():
    tree = _toy_tree()
    expected = _toy_history(tree)
    policy = _ToyPolicy(tree)

    def replace():
        copied = tree.clone()
        _find(copied, TOY_SERIES).values_list[0].value = 1.0
        policy.parameters = copied

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, replace)
    assert _toy_history(policy.parameters) == expected


def test_a_refused_write_to_a_shared_tree_returns_the_policy_to_it():
    tree = mark_tree_shared(_toy_tree())
    expected = _toy_history(tree)
    policy = with_parameter_barrier(_ToyPolicy(tree))
    cache = policy._parameters_at_instant_cache

    def assign():
        # Read with the barrier armed, so it copies the tree first.
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0

    with policy.detaching_parameters():
        with pytest.raises(DerivedSeriesWriteError):
            apply_refusing_series_writes(policy, None, assign)
    assert policy.__dict__["shared_parameters"] is tree
    assert policy._parameters_at_instant_cache is cache
    assert _toy_history(tree) == expected


def test_a_write_before_an_inner_check_is_found_by_the_outer_one():
    """A check inside a reform compares the series with the state it finds,
    after a write the reform made before it, so it passes; the check around
    the whole reform still finds the write and puts the series back."""
    tree = _toy_tree()
    expected = _toy_history(tree)
    policy = _ToyPolicy(tree)

    def reform():
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0
        apply_refusing_series_writes(policy, None, lambda: None)

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, reform)
    assert _toy_history(tree) == expected


def test_an_inner_refusal_puts_back_every_series_the_reform_wrote():
    """When a check inside the reform refuses one series, the check around
    the reform puts back every series the reform wrote, not only the one the
    inner check named, and leaves none marked modified."""
    tree = _toy_tree()
    expected = {
        path: _toy_history(tree, path) for path in (TOY_SERIES, TOY_OTHER_SERIES)
    }
    policy = _ToyPolicy(tree)

    def reform():
        _find(policy.parameters, TOY_SERIES).update(
            start=instant("2024-01-01"), value=1.0
        )
        # Refused by key before it writes; it names only the other series.
        apply_refusing_series_writes(
            policy, {TOY_OTHER_SERIES: {"2025-01-01": 1.0}}, lambda: None
        )

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, reform)
    for path, history in expected.items():
        assert _toy_history(tree, path) == history
        assert not _find(tree, path).modified


def test_a_series_marked_at_the_value_it_had_is_a_write_on_a_built_system():
    """On a built system a series the reform marks with ``Parameter.update``
    is a write even at the value it had, as a supplied system's check
    (``refuse_direct_writes``) would find it, and the rollback puts back the
    unmarked series. A mark from before the reform is not the reform's."""
    tree = _toy_tree()
    expected = _toy_history(tree)
    policy = _ToyPolicy(tree)
    policy._per_capita_uprating_built = True
    before = per_capita_series_state(tree)
    series = _find(tree, TOY_SERIES)
    latest = series.values_list[0]
    series.update(start=instant(latest.instant_str), value=latest.value)
    assert written_per_capita_series(tree, before) == {}
    assert _written_series(policy, tree, before) == {TOY_SERIES: TOY_TOTAL}
    put_back_per_capita_series(tree, before)
    assert _toy_history(tree) == expected
    assert not _find(tree, TOY_SERIES).modified
    _find(tree, TOY_OTHER_SERIES).modified = True
    assert _written_series(policy, tree, per_capita_series_state(tree)) == {}


def test_a_copy_taken_while_a_check_is_open_inherits_no_open_check():
    """``modify_parameters`` leaves the series alone while a check is open,
    so the count of open checks must close with each check, even one that
    raises, and must not pass to a copy of the system taken meanwhile."""
    policy = _ToyPolicy(_toy_tree())
    copies = []

    def reform():
        assert _open_series_checks(policy) == 1
        copies.append(copy.copy(policy))

    apply_refusing_series_writes(policy, None, reform)
    assert _open_series_checks(policy) == 0
    assert _open_series_checks(copies[0]) == 0

    def refused():
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, refused)
    assert _open_series_checks(policy) == 0


def test_a_tree_copied_from_the_baseline_is_not_a_write():
    """Core's ``Reform.modify_parameters`` puts a copy of the baseline's tree,
    with the modifier's changes, in place of the reform's own. Its series lag
    a total the modifier raised, as after any total reform until the
    rebuild; that is not a write. A value assigned on top of it is."""
    baseline_tree = _toy_tree()
    own = _toy_tree()
    _find(own, TOY_TOTAL).update(start=instant("2025-01-01"), value=330.0)
    _add_per_capita_parameter(own, TOY_TOTAL)
    policy = _ToyPolicy(own)
    policy.baseline = _ToyPolicy(baseline_tree)
    state = per_capita_series_state(own)

    copied = baseline_tree.clone()
    _find(copied, TOY_TOTAL).update(start=instant("2025-01-01"), value=440.0)
    policy.parameters = copied
    assert _written_series(policy, own, state) == {}
    _find(copied, TOY_SERIES).values_list[0].value = 1.0
    assert _written_series(policy, own, state) == {TOY_SERIES: TOY_TOTAL}


def test_a_refresh_rebuilds_a_tree_a_reform_put_in_place_though_marked_shared(
    monkeypatch,
):
    """Core's ``Reform.modify_parameters`` installs a deep copy of its
    baseline's tree, which carries the baseline's shared mark. The refresh
    after the reform tells it from the tree it held before by identity, so
    it still puts back a series an input reads."""
    economic_assumptions = importlib.import_module(
        "policyengine_us.data.economic_assumptions"
    )
    monkeypatch.setattr(economic_assumptions, "MICRODATA_UPRATING_OVERRIDES", {})
    policy = with_parameter_barrier(_ToyPolicy(_spending_tree()))
    policy._per_capita_uprating_built = True
    policy.variables = {"reads_the_series": _StubInput(per_capita_path(SPENDING_TOTAL))}
    before = policy.__dict__["shared_parameters"]
    mark_tree_shared(before)
    replaced = mark_tree_shared(_spending_tree())
    policy.parameters = replaced
    assert refresh_per_capita_series_after_reform(policy, before) is True
    assert _find(replaced, per_capita_path(SPENDING_TOTAL)) is not None
    # The tree it held before is left alone.
    assert refresh_per_capita_series_after_reform(policy, replaced) is False
