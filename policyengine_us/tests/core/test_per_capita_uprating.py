"""Dollar inputs uprate by per-capita growth, so weighted totals track the
national totals they follow instead of counting population growth twice."""

import sys
import types
from copy import copy
from functools import lru_cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.periods import YEAR, instant
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.variables import Variable

from policyengine_us import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.data.economic_assumptions import (
    MICRODATA_UPRATING_OVERRIDES,
    _resolve_uprating_parameter,
    extend_single_year_dataset,
)
from policyengine_us.parameters.uprating_extensions import (
    round_social_security_amount,
)
from policyengine_us.entities import Person
from policyengine_us.reforms.ssa import apply_trustees_2025_economic_assumptions
from policyengine_us.system import (
    ScoringOnlyUpratingCheck,
    _core_uprating_factor,
    system,
)
from policyengine_us.tests.microsimulation.data.fixtures.test_extend_single_year_dataset import (  # noqa: E501
    MockSystem,
    MockVariable,
    build_mock_parameters,
)
from policyengine_us.tools.per_capita_uprating import (
    DERIVED_FROM,
    PER_CAPITA_SUFFIX,
    POPULATION_PATH,
    _add_per_capita_parameter,
    _is_unclassified_calibration_path,
    add_per_capita_uprating,
    is_national_total_path,
    per_capita_path,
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
    def __init__(self, uprating, parameters=None):
        self.variables = {"stub": _StubVariable(uprating)}
        self.parameters = parameters


def test_unclassified_calibration_path_is_rejected():
    with pytest.raises(ValueError, match="national-total family"):
        add_per_capita_uprating(_StubSystem("calibration.gov.aca.spending.state.AL"))


# CBO's OASI and DI series by beneficiary type sit in a national-total family,
# but only the outlays are dollar totals. The counts, averages and flows are
# marked ``national_total: false``: kept for scoring, never divided by
# population, never an uprating path.
OASDI = "calibration.gov.cbo.oasdi"
OASDI_SCORING_ONLY = (
    f"{OASDI}.oasi.beneficiaries.total",
    f"{OASDI}.oasi.average_monthly_benefit.survivor_children",
    f"{OASDI}.di.disabled_worker_flows.awards",
)
OASDI_OUTLAYS = f"{OASDI}.oasi.outlays.total"
OASDI_TEST_POPULATION = 340e6


def _oasdi_tree(uprating=None):
    """The smallest tree the per-capita build runs on: national population,
    the CBO OASDI series loaded from their YAML files, and, given
    ``uprating``, one parameter that uprates by it."""
    from pathlib import Path

    from policyengine_core.parameters import (
        ParameterNode,
        propagate_parameter_metadata,
    )

    directory = (
        Path(__file__).resolve().parents[2] / "parameters" / OASDI.replace(".", "/")
    )
    population = {"values": {"2024-01-01": OASDI_TEST_POPULATION}}
    data = {"calibration": {"gov": {"census": {"populations": {"total": population}}}}}
    if uprating is not None:
        data["threshold"] = {
            "values": {"2025-01-01": 1.0},
            "metadata": {"uprating": uprating},
        }
    tree = ParameterNode("", data=data)
    cbo = ParameterNode("calibration.gov.cbo", data={})
    cbo.add_child("oasdi", ParameterNode(OASDI, directory_path=str(directory)))
    tree.calibration.gov.add_child("cbo", cbo)
    return propagate_parameter_metadata(tree)


def test_cbo_oasdi_counts_averages_and_flows_are_not_national_totals():
    from policyengine_core.parameters import Parameter

    from policyengine_us.tools.per_capita_uprating import is_scoring_only_path

    parameters = system.parameters
    series = {
        node.name
        for node in parameters.calibration.gov.cbo.oasdi.get_descendants()
        if isinstance(node, Parameter)
    }
    scoring_only = {path for path in series if ".outlays." not in path}
    assert len(scoring_only) == 32
    assert len(series - scoring_only) == 13
    for path in scoring_only:
        # The path alone is in a national-total family; the tree says otherwise.
        assert is_national_total_path(path)
        assert not is_national_total_path(path, parameters)
        assert is_scoring_only_path(parameters, path)
        assert is_scoring_only_path(parameters, per_capita_path(path))
    for path in series - scoring_only:
        assert is_national_total_path(path, parameters)
        assert not is_scoring_only_path(parameters, path)


@pytest.mark.parametrize("by_per_capita_name", [False, True])
@pytest.mark.parametrize("series", OASDI_SCORING_ONLY)
def test_parameter_uprating_by_a_scoring_only_series_is_rejected(
    series, by_per_capita_name
):
    """Without the marker, a ``<count>_per_capita`` reference would build a
    count divided by population, and a direct reference would grow the
    parameter with a count or an average."""
    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    uprating = per_capita_path(series) if by_per_capita_name else series
    tree = _oasdi_tree(uprating)
    with pytest.raises(ValueError) as error:
        add_per_capita_parameters_for_parameter_uprating(tree)
    assert f"Parameter threshold uprates by {uprating}" in str(error.value)
    assert _find(tree, per_capita_path(series)) is None


def test_parameter_uprating_by_cbo_oasdi_outlays_builds_their_per_capita_series():
    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    tree = _oasdi_tree(per_capita_path(OASDI_OUTLAYS))
    add_per_capita_parameters_for_parameter_uprating(tree)
    derived = _find(tree, per_capita_path(OASDI_OUTLAYS))
    assert derived.metadata[DERIVED_FROM] == OASDI_OUTLAYS
    total = _find(tree, OASDI_OUTLAYS)
    assert derived("2030-01-01") == pytest.approx(
        total("2030-01-01") / OASDI_TEST_POPULATION, rel=1e-12
    )


@pytest.mark.parametrize("by_per_capita_name", [False, True])
@pytest.mark.parametrize("user", ["Variable stub", "Dataset column stub"])
def test_variable_or_dataset_column_uprating_by_a_scoring_only_series_is_rejected(
    user, by_per_capita_name, monkeypatch
):
    """Without the marker, the build would give the series a per-capita
    sibling and point the variable, or the dataset column, at it."""
    from policyengine_us.tools.per_capita_uprating import _find

    series = OASDI_SCORING_ONLY[0]
    uprating = per_capita_path(series) if by_per_capita_name else series
    tree = _oasdi_tree()
    if user == "Variable stub":
        stub = _StubSystem(uprating, parameters=tree)
    else:
        monkeypatch.setitem(MICRODATA_UPRATING_OVERRIDES, "stub", uprating)
        stub = _StubSystem(None, parameters=tree)
    with pytest.raises(ValueError) as error:
        add_per_capita_uprating(stub)
    assert f"{user} uprates by {uprating}" in str(error.value)
    assert _find(tree, per_capita_path(series)) is None


@pytest.mark.parametrize("user", ["Variable stub", "Dataset column stub"])
def test_a_marked_per_capita_sibling_is_checked_before_it_is_refreshed(
    user, monkeypatch
):
    """A variable or dataset column that names an unmarked national total
    uprates by the total's ``_per_capita`` sibling. If that sibling, built
    earlier, carries the marker, the refresh would replace it without the
    marker and point the user at it, so the build checks the sibling first
    and leaves it in place."""
    from policyengine_us.data import economic_assumptions
    from policyengine_us.tools.per_capita_uprating import (
        NATIONAL_TOTAL_MARKER,
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    sibling_path = per_capita_path(OASDI_OUTLAYS)
    tree = _oasdi_tree(sibling_path)
    add_per_capita_parameters_for_parameter_uprating(tree)
    sibling = _find(tree, sibling_path)
    sibling.metadata[NATIONAL_TOTAL_MARKER] = False
    by_column = user == "Dataset column stub"
    monkeypatch.setattr(
        economic_assumptions,
        "MICRODATA_UPRATING_OVERRIDES",
        {"stub": OASDI_OUTLAYS} if by_column else {},
    )
    stub = _StubSystem(None if by_column else OASDI_OUTLAYS, parameters=tree)
    with pytest.raises(ValueError) as error:
        add_per_capita_uprating(stub)
    assert f"{user} (through {OASDI_OUTLAYS}) uprates by {sibling_path}" in str(
        error.value
    )
    assert _find(tree, sibling_path) is sibling


@pytest.mark.parametrize("marked", ["sibling", "total"])
@pytest.mark.parametrize("user", ["Variable stub", "Dataset column stub"])
def test_a_copy_of_a_derived_series_cannot_refresh_a_marked_sibling(
    user, marked, monkeypatch
):
    """A derived series names its total in ``derived_from``, and the build
    refreshes that total's own ``_per_capita`` sibling from it. An unmarked
    copy placed elsewhere carries the same ``derived_from``, so a user of the
    copy would have the build replace a marked sibling without its marker, or
    divide a marked series by population. The build checks that sibling
    first."""
    from policyengine_us.data import economic_assumptions
    from policyengine_us.tools.per_capita_uprating import (
        NATIONAL_TOTAL_MARKER,
        _find,
        add_per_capita_parameters_for_parameter_uprating,
        detached_copy,
    )

    sibling_path = per_capita_path(OASDI_OUTLAYS)
    tree = _oasdi_tree(sibling_path)
    add_per_capita_parameters_for_parameter_uprating(tree)
    sibling = _find(tree, sibling_path)
    copy_of_sibling = detached_copy(sibling)
    if marked == "sibling":
        total = OASDI_OUTLAYS
        sibling.metadata[NATIONAL_TOTAL_MARKER] = False
    else:
        total = OASDI_SCORING_ONLY[0]
        copy_of_sibling.metadata[DERIVED_FROM] = total
    tree.add_child("grafted", copy_of_sibling)
    by_column = user == "Dataset column stub"
    monkeypatch.setattr(
        economic_assumptions,
        "MICRODATA_UPRATING_OVERRIDES",
        {"stub": "grafted"} if by_column else {},
    )
    stub = _StubSystem(None if by_column else "grafted", parameters=tree)
    with pytest.raises(ValueError) as error:
        add_per_capita_uprating(stub)
    assert f"{user} (derived from {total}) uprates by {per_capita_path(total)}" in str(
        error.value
    )
    assert _find(tree, sibling_path) is sibling
    assert sibling.metadata.get(NATIONAL_TOTAL_MARKER) is (
        False if marked == "sibling" else None
    )
    assert _find(tree, per_capita_path(OASDI_SCORING_ONLY[0])) is None


@pytest.mark.parametrize("by_per_capita_name", [False, True])
@pytest.mark.parametrize("series", OASDI_SCORING_ONLY)
def test_dataset_extension_rejects_a_scoring_only_series(series, by_per_capita_name):
    """Extension names the column whose uprating path is marked."""
    from types import SimpleNamespace

    from policyengine_us.data.economic_assumptions import (
        _apply_single_year_uprating,
    )

    uprating = per_capita_path(series) if by_per_capita_name else series
    stub = SimpleNamespace(
        variables={"stub": SimpleNamespace(uprating=uprating)},
        parameters=system.parameters,
    )
    frames = [
        SimpleNamespace(
            time_period=year,
            table_names=("person",),
            tables=(pd.DataFrame({"stub": [1.0]}),),
        )
        for year in (2025, 2026)
    ]
    with pytest.raises(ValueError) as error:
        _apply_single_year_uprating(frames[1], frames[0], stub)
    assert f"Dataset column stub uprates by {uprating}" in str(error.value)


@pytest.mark.parametrize(
    "name, uprating",
    [
        ("threshold", "beneficiaries.total"),
        ("threshold", "beneficiaries.total_per_capita"),
        (
            "gov.contrib.scoring.threshold",
            "gov.contrib.scoring.beneficiaries.total",
        ),
    ],
)
def test_relocated_parameter_uprating_by_a_scoring_only_series_is_rejected(
    name, uprating
):
    """Core resolves the uprating of a parameter whose name differs from its
    path relative to where it sits before trying it from the root, so the
    check reads the path core resolves, not the string as written."""
    from policyengine_core.parameters import Parameter

    from policyengine_us.tools.per_capita_uprating import (
        add_per_capita_parameters_for_parameter_uprating,
    )

    tree = _oasdi_tree()
    tree.calibration.gov.cbo.oasdi.oasi.add_child(
        "threshold",
        Parameter(
            name,
            data={"values": {"2025-01-01": 100.0}, "metadata": {"uprating": uprating}},
        ),
    )
    with pytest.raises(ValueError) as error:
        add_per_capita_parameters_for_parameter_uprating(tree)
    assert f"uprates by {OASDI}.oasi.beneficiaries.total" in str(error.value)


def test_scoring_only_series_extended_by_itself_is_rejected():
    """``uprating: self`` would extend a marked series past CBO's last year
    with its own growth."""
    from policyengine_us.tools.per_capita_uprating import (
        add_per_capita_parameters_for_parameter_uprating,
    )

    series = OASDI_SCORING_ONLY[0]
    tree = _oasdi_tree()
    tree.calibration.gov.cbo.oasdi.oasi.beneficiaries.total.metadata["uprating"] = (
        "self"
    )
    with pytest.raises(ValueError) as error:
        add_per_capita_parameters_for_parameter_uprating(tree)
    assert f"Parameter {series} (uprating: self) uprates by {series}" in str(
        error.value
    )


def test_relocated_or_self_uprating_by_an_unmarked_series_is_accepted():
    from policyengine_core.parameters import Parameter

    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    tree = _oasdi_tree()
    tree.calibration.gov.cbo.oasdi.oasi.add_child(
        "threshold",
        Parameter(
            "threshold",
            data={
                "values": {"2025-01-01": 100.0},
                "metadata": {"uprating": "outlays.total"},
            },
        ),
    )
    tree.calibration.gov.cbo.oasdi.oasi.outlays.total.metadata["uprating"] = "self"
    add_per_capita_parameters_for_parameter_uprating(tree)
    assert _find(tree, per_capita_path(OASDI_OUTLAYS)) is None


@pytest.mark.parametrize("scoped_is_marked", [False, True])
def test_the_check_reads_the_series_core_reads(scoped_is_marked):
    """A parameter named under one OASI node and grafted under another uprates
    by a series under the first. Core reads the same series under the node
    the parameter now sits in, which exists, and never the reference as
    written, so the check rejects exactly when that series is marked."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.parameters.operations.uprate_parameters import (
        get_parameter_paths,
        get_uprating_parameter,
    )

    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    marked, unmarked = f"{OASDI}.oasi.beneficiaries", f"{OASDI}.oasi.outlays"
    named, grafted = (unmarked, marked) if scoped_is_marked else (marked, unmarked)
    reference = f"{named}.total"
    tree = _oasdi_tree()
    threshold = Parameter(
        f"{named}.threshold",
        data={"values": {"2025-01-01": 100.0}, "metadata": {"uprating": reference}},
    )
    _find(tree, grafted).add_child("threshold", threshold)
    read = get_uprating_parameter(tree, threshold, reference, get_parameter_paths(tree))
    assert read is _find(tree, f"{grafted}.total")
    if scoped_is_marked:
        with pytest.raises(ValueError) as error:
            add_per_capita_parameters_for_parameter_uprating(tree)
        assert f"uprates by {grafted}.total" in str(error.value)
    else:
        add_per_capita_parameters_for_parameter_uprating(tree)


def test_the_check_reads_a_per_capita_series_the_build_adds_first():
    """Grafted from ``oasi.outlays`` to ``oasi.beneficiaries``, a parameter
    that uprates by OASI outlays per capita first names the per-capita series
    of beneficiaries, which is marked and never built, then the reference as
    written, which the build adds. Core reads the added series, so the build
    accepts the parameter."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.parameters.operations.uprate_parameters import (
        get_parameter_paths,
        get_uprating_parameter,
    )

    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    reference = per_capita_path(OASDI_OUTLAYS)
    tree = _oasdi_tree()
    threshold = Parameter(
        f"{OASDI}.oasi.outlays.threshold",
        data={"values": {"2025-01-01": 100.0}, "metadata": {"uprating": reference}},
    )
    tree.calibration.gov.cbo.oasdi.oasi.beneficiaries.add_child("threshold", threshold)
    add_per_capita_parameters_for_parameter_uprating(tree)
    read = get_uprating_parameter(tree, threshold, reference, get_parameter_paths(tree))
    assert read is _find(tree, reference)
    assert read.metadata[DERIVED_FROM] == OASDI_OUTLAYS


def test_the_check_reads_uprating_on_leaves_only():
    """Core uprates leaves only. A node named under ``oasi.beneficiaries`` and
    grafted under ``oasi.outlays`` carries the same ``uprating`` as its leaf;
    core reads OASI outlays for the leaf, and never the node's reference as
    written, so the build accepts both."""
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.parameters.operations.uprate_parameters import (
        get_parameter_paths,
        get_uprating_parameter,
    )

    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    reference = f"{OASDI}.oasi.beneficiaries.total"
    uprating = {"uprating": reference}
    node = ParameterNode(
        f"{OASDI}.oasi.beneficiaries.extra",
        data={
            "metadata": uprating,
            "amount": {"values": {"2025-01-01": 100.0}, "metadata": uprating},
        },
    )
    tree = _oasdi_tree()
    tree.calibration.gov.cbo.oasdi.oasi.outlays.add_child("extra", node)
    read = get_uprating_parameter(
        tree, node.amount, reference, get_parameter_paths(tree)
    )
    assert read is _find(tree, OASDI_OUTLAYS)
    add_per_capita_parameters_for_parameter_uprating(tree)


@pytest.mark.parametrize("marked", [None, "scale", "bracket", "leaf"])
def test_a_marker_on_a_scale_bracket_or_leaf_counts(marked):
    """A path through a scale's bracket, as core's ``get_parameter`` reads
    it, finds a marker on the scale, the bracket or the leaf."""
    from policyengine_core.parameters import ParameterNode

    from policyengine_us.tools.per_capita_uprating import is_scoring_only_path

    flag = {"national_total": False}
    leaf = {"values": {"2025-01-01": 1_000}}
    bracket = {"threshold": {"values": {"2025-01-01": 0}}, "amount": leaf}
    scale = {"brackets": [bracket]}
    if marked == "scale":
        scale["metadata"] = flag
    elif marked == "bracket":
        bracket["metadata"] = flag
    elif marked == "leaf":
        leaf["metadata"] = flag
    tree = ParameterNode(
        "", data={"calibration": {"gov": {"irs": {"soi": {"counts": scale}}}}}
    )
    path = "calibration.gov.irs.soi.counts[0].amount"
    assert is_scoring_only_path(tree, path) is (marked is not None)
    assert is_scoring_only_path(tree, per_capita_path(path)) is (marked is not None)


def test_parameters_sharing_a_name_each_get_their_per_capita_series():
    """Two parameters grafted under different nodes keep the same name. Each
    reference builds its own per-capita series."""
    from policyengine_core.parameters import Parameter

    from policyengine_us.tools.per_capita_uprating import (
        _find,
        add_per_capita_parameters_for_parameter_uprating,
    )

    totals = [f"{OASDI}.oasi.outlays.total", f"{OASDI}.di.outlays.total"]
    tree = _oasdi_tree()
    for total in totals:
        _find(tree, total.removesuffix(".outlays.total")).add_child(
            "threshold",
            Parameter(
                "threshold",
                data={
                    "values": {"2025-01-01": 100.0},
                    "metadata": {"uprating": per_capita_path(total)},
                },
            ),
        )
    add_per_capita_parameters_for_parameter_uprating(tree)
    for total in totals:
        assert _find(tree, per_capita_path(total)).metadata[DERIVED_FROM] == total


class scoring_only_uprated_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Income a test reform uprates by a scoring-only CBO count"
    uprating = OASDI_SCORING_ONLY[0]


class _UprateByScoringOnlyCount(Reform):
    def apply(self):
        self.update_variable(scoring_only_uprated_income)


class _NeutralizeIncomeTax(Reform):
    def apply(self):
        self.neutralize_variable("income_tax")


@pytest.mark.parametrize(
    "reform",
    [_UprateByScoringOnlyCount, (_NeutralizeIncomeTax, _UprateByScoringOnlyCount)],
    ids=["reform", "tuple"],
)
def test_reform_on_a_running_simulation_cannot_uprate_by_a_scoring_only_series(
    reform,
):
    """``Simulation.apply_reform`` registers a reform's variables after the
    build's checks have run. The check must still reject a scoring-only
    series, and must not clone the shared tree to do it."""
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {BASE_YEAR: 40}}},
            "households": {"household": {"members": ["adult"]}},
        }
    )
    policy = simulation.tax_benefit_system
    with pytest.raises(ValueError) as error:
        simulation.apply_reform(reform)
    assert (
        f"Variable scoring_only_uprated_income uprates by {OASDI_SCORING_ONLY[0]}"
        in str(error.value)
    )
    assert "scoring_only_uprated_income" not in policy.variables
    # A variable-only reform keeps sharing the imported tree.
    assert policy.parameters is system.parameters


RENTAL_INCOME_PER_CAPITA = "calibration.gov.irs.soi.rental_income_per_capita"
SINGLE_STANDARD_DEDUCTION = "gov.irs.deductions.standard.amount.SINGLE"


def _raise_the_deduction_and_mark_rental_income(parameters):
    """A modifier the per-capita step rejects after it has run: it raises a
    threshold and marks the series ``rental_income`` uprates by."""
    from policyengine_us.tools.per_capita_uprating import NATIONAL_TOTAL_MARKER

    parameters.get_child(SINGLE_STANDARD_DEDUCTION).update(
        start=instant(f"{BASE_YEAR + 2}-01-01"), value=50_000
    )
    series = parameters.get_child(RENTAL_INCOME_PER_CAPITA)
    series.metadata = {**series.metadata, NATIONAL_TOTAL_MARKER: False}
    return parameters


class _RaiseTheDeductionAndMarkRentalIncome(Reform):
    def apply(self):
        self.modify_parameters(_raise_the_deduction_and_mark_rental_income)


def _earner():
    return _one_adult(employment_income={BASE_YEAR + 2: 60_000})


def test_a_rejected_reform_gives_a_simulation_back_its_borrowed_policy():
    """A simulation without a reform borrows the shared tree, so a reform
    writes to a private copy. When the per-capita step rejects the reform,
    the simulation gets the borrowed tree back, with its at-instant cache:
    the threshold the reform raised, the cached result and the policy a
    branch follows are those before the reform, and it still calculates."""
    from policyengine_us.spm import parameters_without_detaching
    from policyengine_us.tools.per_capita_uprating import (
        NATIONAL_TOTAL_MARKER,
        ScoringOnlyUpratingError,
    )

    simulation = Simulation(situation=_earner())
    policy = simulation.tax_benefit_system
    tree = parameters_without_detaching(policy)
    assert tree is system.parameters
    cache = policy._parameters_at_instant_cache
    branch = simulation.get_branch("follows_the_policy", clone_system=False)
    year = BASE_YEAR + 2
    deduction = tree.get_child(SINGLE_STANDARD_DEDUCTION)(f"{year}-01-01")
    income_tax = simulation.calculate("income_tax", year)[0]
    with pytest.raises(ScoringOnlyUpratingError, match=RENTAL_INCOME_PER_CAPITA):
        simulation.apply_reform(_RaiseTheDeductionAndMarkRentalIncome)
    assert parameters_without_detaching(policy) is tree
    assert policy._parameters_at_instant_cache is cache
    assert parameters_without_detaching(branch.tax_benefit_system) is tree
    assert tree.get_child(SINGLE_STANDARD_DEDUCTION)(f"{year}-01-01") == deduction
    assert (
        NATIONAL_TOTAL_MARKER not in tree.get_child(RENTAL_INCOME_PER_CAPITA).metadata
    )
    assert simulation.calculate("income_tax", year)[0] == income_tax
    # A period not yet calculated runs the calculation check.
    assert simulation.calculate("employment_income", year + 1)[0] > 0


@pytest.mark.parametrize("route", ["private tree", "variables changed first"])
def test_a_rejected_reform_that_cannot_be_undone_stops_the_simulation(route):
    """A simulation built with a reform holds a private tree, which the
    rejected reform has already changed. A reform whose earlier part changed
    the registered variables may have rebound or dropped holders. Neither
    can be put back, so every later calculation raises."""
    from policyengine_us.spm import parameters_without_detaching, tree_is_shared
    from policyengine_us.tools.per_capita_uprating import ScoringOnlyUpratingError

    if route == "private tree":
        simulation = Simulation(
            situation=_earner(),
            reform={SINGLE_STANDARD_DEDUCTION: {"2026-01-01.2026-12-31": 20_000}},
        )
        reform = _RaiseTheDeductionAndMarkRentalIncome
    else:
        simulation = Simulation(situation=_earner())
        reform = (_NeutralizeIncomeTax, _RaiseTheDeductionAndMarkRentalIncome)
    assert tree_is_shared(
        parameters_without_detaching(simulation.tax_benefit_system)
    ) == (route != "private tree")
    with pytest.raises(ScoringOnlyUpratingError, match=RENTAL_INCOME_PER_CAPITA):
        simulation.apply_reform(reform)
    with pytest.raises(
        ValueError, match="rejected a reform after the reform had changed it"
    ):
        simulation.calculate("taxable_income", BASE_YEAR + 2)


def test_reform_set_on_a_built_system_cannot_uprate_by_a_scoring_only_series():
    policy = copy(system)
    policy.variables = dict(system.variables)
    with pytest.raises(ValueError) as error:
        policy.apply_reform_set(_UprateByScoringOnlyCount)
    assert (
        f"Variable scoring_only_uprated_income uprates by {OASDI_SCORING_ONLY[0]}"
        in str(error.value)
    )
    assert "scoring_only_uprated_income" not in policy.variables
    assert "scoring_only_uprated_income" not in system.variables


class cpi_uprated_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Income a test reform uprates by CPI-U"
    uprating = CPI_U


class _UprateByCpi(Reform):
    def apply(self):
        self.update_variable(cpi_uprated_income)


class _UprateByCpiAndByScoringOnlyCount(Reform):
    def apply(self):
        self.update_variable(cpi_uprated_income)
        self.update_variable(scoring_only_uprated_income)


def _one_adult(**inputs):
    return {
        "people": {"adult": {"age": {BASE_YEAR: 40}, **inputs}},
        "households": {"household": {"members": ["adult"]}},
    }


def test_a_core_reform_cannot_uprate_by_a_scoring_only_series(monkeypatch):
    """``apply_reform`` given a reform's import path builds a core ``Reform``
    instance, which registers variables through core's own loader, and a
    simulation accepts that system. Calculating the variable must raise,
    while one that uprates by CPI-U still uprates."""
    module = types.ModuleType("scoring_only_core_reform")
    module.Reform = _UprateByCpiAndByScoringOnlyCount
    monkeypatch.setitem(sys.modules, module.__name__, module)
    policy = system.apply_reform(f"{module.__name__}.Reform")
    # Core's loader registered the variable without the country check.
    assert not isinstance(policy, CountryTaxBenefitSystem)
    assert "scoring_only_uprated_income" in policy.variables
    simulation = Simulation(
        tax_benefit_system=policy,
        situation=_one_adult(
            cpi_uprated_income={BASE_YEAR: 1_000},
            scoring_only_uprated_income={BASE_YEAR: 1_000},
        ),
    )
    assert simulation.calculate("cpi_uprated_income", BASE_YEAR + 1)[0] == (
        pytest.approx(1_000 * _growth(CPI_U, BASE_YEAR + 1))
    )
    with pytest.raises(ValueError) as error:
        simulation.calculate("scoring_only_uprated_income", BASE_YEAR + 1)
    assert (
        f"Variable scoring_only_uprated_income uprates by {OASDI_SCORING_ONLY[0]}"
        in str(error.value)
    )


def test_uprating_set_after_registration_is_checked_when_calculated():
    simulation = Simulation(situation=_one_adult())
    # Registered through the country loader, which accepts CPI-U.
    simulation.apply_reform(_UprateByCpi)
    simulation.set_input("cpi_uprated_income", BASE_YEAR, [1_000])
    # This simulation's own variable object, not the shared system's.
    policy = simulation.tax_benefit_system
    assert "cpi_uprated_income" not in system.variables
    policy.variables["cpi_uprated_income"].uprating = OASDI_SCORING_ONLY[0]
    with pytest.raises(ValueError) as error:
        simulation.calculate("cpi_uprated_income", BASE_YEAR + 1)
    assert f"Variable cpi_uprated_income uprates by {OASDI_SCORING_ONLY[0]}" in str(
        error.value
    )


@pytest.mark.parametrize("simulation_class", [Simulation, Microsimulation])
def test_both_simulation_classes_check_uprating_before_core(simulation_class):
    order = simulation_class.__mro__
    assert ScoringOnlyUpratingCheck in order
    assert order.index(ScoringOnlyUpratingCheck) < order.index(CoreSimulation)


@pytest.mark.parametrize("by_per_capita_name", [False, True])
def test_the_us_uprating_factor_rejects_a_scoring_only_series(by_per_capita_name):
    """Long-term care insurance income also uprates through this helper,
    when a situation is preprocessed or an input is set, outside
    ``_calculate``. The helper returns 1 on any failure, so the check must
    raise before its ``try``."""
    path = OASDI_SCORING_ONLY[0] + (PER_CAPITA_SUFFIX if by_per_capita_name else "")
    with pytest.raises(ValueError) as error:
        _core_uprating_factor(
            system.parameters,
            path,
            instant(f"{BASE_YEAR}-01-01"),
            instant(f"{BASE_YEAR + 1}-01-01"),
            user="Variable stub",
        )
    assert f"Variable stub uprates by {path}" in str(error.value)


def test_a_non_string_uprating_is_left_to_core():
    """Core sets ``uprating`` as a string. Anything else fails inside the
    helper's ``try``, as it did before the check, giving no uprating."""
    factor = _core_uprating_factor(
        system.parameters,
        3,
        instant(f"{BASE_YEAR}-01-01"),
        instant(f"{BASE_YEAR + 1}-01-01"),
    )
    assert factor == 1.0


def _build_with_core_builder(policy, situation):
    from policyengine_core.simulations import SimulationBuilder

    return SimulationBuilder().build_from_dict(policy, situation)


def _build_with_core_simulation(policy, situation):
    return CoreSimulation(tax_benefit_system=policy, situation=situation)


@pytest.mark.parametrize(
    "build", [_build_with_core_builder, _build_with_core_simulation]
)
def test_cores_own_simulation_classes_check_uprating_too(monkeypatch, build):
    """Core's ``SimulationBuilder``, which the YAML test runner uses, and
    core's ``Simulation`` build core's own class, without
    ``ScoringOnlyUpratingCheck``. Given a core ``Reform`` of the US system,
    calculating a variable that uprates by a marked series must still raise,
    while one that uprates by CPI-U still uprates."""
    module = types.ModuleType("scoring_only_core_builder_reform")
    module.Reform = _UprateByCpiAndByScoringOnlyCount
    monkeypatch.setitem(sys.modules, module.__name__, module)
    policy = system.apply_reform(f"{module.__name__}.Reform")
    simulation = build(
        policy,
        _one_adult(
            cpi_uprated_income={BASE_YEAR: 1_000},
            scoring_only_uprated_income={BASE_YEAR: 1_000},
        ),
    )
    assert not isinstance(simulation, ScoringOnlyUpratingCheck)
    assert simulation.calculate("cpi_uprated_income", BASE_YEAR + 1)[0] == (
        pytest.approx(1_000 * _growth(CPI_U, BASE_YEAR + 1))
    )
    with pytest.raises(ValueError) as error:
        simulation.calculate("scoring_only_uprated_income", BASE_YEAR + 1)
    assert (
        f"Variable scoring_only_uprated_income uprates by {OASDI_SCORING_ONLY[0]}"
        in str(error.value)
    )


LTCI_INCOME = "medicaid_ltss_long_term_care_insurance_income"


def test_long_term_care_insurance_input_raises_before_it_is_written():
    """Storing long-term care insurance income resynchronizes later months
    by the variable's ``uprating`` inside a handler that swallows every
    error, so ``set_input`` checks that path first and raises before it
    writes anything."""

    class medicaid_ltss_long_term_care_insurance_income(Variable):
        # Core's update_variable keeps every other attribute of the original.
        uprating = CPI_U

    class _LtciByCpi(Reform):
        def apply(self):
            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    simulation = Simulation(situation=_one_adult())
    # Registered through the country loader, which accepts CPI-U.
    simulation.apply_reform(_LtciByCpi)
    variable = simulation.tax_benefit_system.variables[LTCI_INCOME]
    assert variable is not system.variables[LTCI_INCOME]
    variable.uprating = OASDI_SCORING_ONLY[0]
    holder = simulation.get_holder(LTCI_INCOME)
    before = list(holder.get_input_periods())
    with pytest.raises(ValueError) as error:
        simulation.set_input(LTCI_INCOME, f"{BASE_YEAR}-01", [100])
    assert f"Variable {LTCI_INCOME} uprates by {OASDI_SCORING_ONLY[0]}" in str(
        error.value
    )
    assert list(holder.get_input_periods()) == before


def test_dataset_extension_checks_the_per_capita_series_it_uses():
    """A column uprated by an unmarked national total grows by the total's
    per-capita sibling, so a marked sibling must raise too."""
    from policyengine_core.parameters import (
        ParameterNode,
        propagate_parameter_metadata,
    )

    values = {"values": {f"{BASE_YEAR}-01-01": 100.0, f"{BASE_YEAR + 1}-01-01": 110.0}}
    marked = {**values, "metadata": {"national_total": False}}
    soi = {"employment_income": values, "employment_income_per_capita": marked}
    tree = propagate_parameter_metadata(
        ParameterNode("", data={"calibration": {"gov": {"irs": {"soi": soi}}}})
    )
    assert is_national_total_path(SOI_EMPLOYMENT, tree)
    with pytest.raises(ValueError) as error:
        _resolve_uprating_parameter(
            tree, SOI_EMPLOYMENT, user="Column employment_income"
        )
    assert (
        f"Column employment_income uprates by {per_capita_path(SOI_EMPLOYMENT)}"
        in str(error.value)
    )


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
