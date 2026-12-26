"""Dollar inputs uprate by per-capita growth, so weighted totals track the
national totals they follow instead of counting population growth twice."""

import copy
import gc
import importlib
import pickle
import sys
import types
from functools import lru_cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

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
from policyengine_us.reforms.ssa import apply_trustees_2025_economic_assumptions
from policyengine_us.model_api import YEAR, Person, Variable
from policyengine_us.spm import (
    BEHAVIORAL_RESPONSE_CACHE_ATTR,
    ForeignParameterTreeError,
    SPMSimulationMixin,
    holds_own_tree,
    mark_tree_shared,
    own_installed_tree,
    record_own_tree,
    refuse_unowned_tree,
    tree_is_shared,
    share_spm_policy,
    unmark_tree_shared,
    with_parameter_barrier,
)
from policyengine_us.system import (
    PerCapitaReformMixin,
    ScoringOnlyUpratingCheck,
    _core_uprating_factor,
    _open_series_checks,
    _refuse_series_written_in_core_replay,
    _series_before_core_replay,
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
    refuse_series_keys,
    remove_per_capita_series,
    restore_per_capita_series,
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


def test_an_unused_marked_per_capita_series_is_not_refreshed():
    """A reform's rebuild visits even series that no variable reads, so it
    must reject a marker there rather than replace the marked node."""
    from policyengine_us.tools.per_capita_uprating import (
        NATIONAL_TOTAL_MARKER,
        ScoringOnlyUpratingError,
        refresh_existing_per_capita_series,
    )

    tree = _oasdi_tree()
    sibling_path = per_capita_path(OASDI_OUTLAYS)
    _add_per_capita_parameter(tree, OASDI_OUTLAYS)
    sibling = _find(tree, sibling_path)
    sibling.metadata[NATIONAL_TOTAL_MARKER] = False
    _find(tree, OASDI_OUTLAYS).update(
        start=instant("2026-01-01"), stop=instant("2026-12-31"), value=500e9
    )
    with pytest.raises(ScoringOnlyUpratingError, match=sibling_path):
        refresh_existing_per_capita_series(tree)
    assert _find(tree, sibling_path) is sibling
    assert sibling.metadata[NATIONAL_TOTAL_MARKER] is False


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


def test_a_rejected_reform_leaves_the_shared_tree_and_still_checks_calculations():
    """A reform the per-capita step rejects raises
    ``ScoringOnlyUpratingError``. As with any reform that raises, core keeps
    what the modifier wrote and the simulation is not refreshed, so the
    caller builds a new one. The simulation borrowed the shared tree, so the
    reform wrote to its own copy: the shared tree keeps its threshold and
    carries no marker. Calculating the variable that uprates by the series
    the reform marked still raises."""
    from policyengine_us.tools.per_capita_uprating import (
        NATIONAL_TOTAL_MARKER,
        ScoringOnlyUpratingError,
    )

    year = BASE_YEAR + 2
    shared = system.parameters
    deduction = shared.get_child(SINGLE_STANDARD_DEDUCTION)(f"{year}-01-01")
    simulation = Simulation(situation=_earner())
    with pytest.raises(ScoringOnlyUpratingError, match=RENTAL_INCOME_PER_CAPITA):
        simulation.apply_reform(_RaiseTheDeductionAndMarkRentalIncome)
    assert shared.get_child(SINGLE_STANDARD_DEDUCTION)(f"{year}-01-01") == deduction
    assert (
        NATIONAL_TOTAL_MARKER not in shared.get_child(RENTAL_INCOME_PER_CAPITA).metadata
    )
    assert system.variables["rental_income"].uprating == RENTAL_INCOME_PER_CAPITA
    with pytest.raises(ScoringOnlyUpratingError, match=RENTAL_INCOME_PER_CAPITA):
        simulation.calculate("rental_income", year)


def test_reform_set_on_a_built_system_cannot_uprate_by_a_scoring_only_series():
    policy = copy.copy(system)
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
    so neither household construction nor a reform applied after it on the
    shared tree reads every variable's uprating: that scan costs about as much
    as the construction. A supplied system is scanned once, since its inputs
    may have loaded where no hook or no series was."""
    tools_module = importlib.import_module("policyengine_us.tools.per_capita_uprating")
    system_module = importlib.import_module("policyengine_us.system")
    real = tools_module.total_uprated_inputs
    scans = []

    def counted(variables, parameters=None):
        scans.append(len(variables))
        return real(variables, parameters)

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


def test_a_refused_reform_reaches_no_branch_of_the_simulation():
    """A dictionary that names a derived series is refused by key, alone or
    in a tuple, before any of the reform applies: the simulation and a branch
    sharing its tree keep that tree, and follow a valid reform afterwards. A
    reform that assigns a value is found by comparison after it applies.
    Nothing is undone, so the simulation keeps the private copy the reform
    wrote to, with the changes of a tuple member applied before it, and is
    discarded; the branch never takes that copy, and keeps the tree they
    shared, every value in it, and its calculations."""
    series = per_capita_path(SOI_SOCIAL_SECURITY)
    unrelated = "gov.ssa.uprating"

    def parent_and_branch():
        parent = Simulation(situation={"people": {"you": {"age": {2026: 70}}}})
        branch = parent.get_branch("scenario")
        tree = parent.tax_benefit_system.__dict__["shared_parameters"]
        return parent, branch, tree

    parent, branch, tree = parent_and_branch()
    expected = {path: _history(parent, path) for path in (series, unrelated)}
    for refused in (
        {series: {"2026-01-01": 1.0}},
        ({unrelated: {"2026-01-01": 500.0}}, {series: {"2026-01-01": 1.0}}),
    ):
        with pytest.raises(ValueError, match="Reform the national total"):
            parent.apply_reform(refused)
        for simulation in (parent, branch):
            assert simulation.tax_benefit_system.__dict__["shared_parameters"] is tree
            for path, values in expected.items():
                assert _history(simulation, path) == values, (refused, path)
            assert simulation.calculate("age", 2026)[0] == 70
    parent.apply_reform({unrelated: {"2026-01-01": 500.0}})
    for simulation in (parent, branch):
        at = simulation.tax_benefit_system.get_parameters_at_instant("2027-01-01")
        assert at.gov.ssa.uprating == 500.0
    for refused in (
        AssignsSocialSecuritySeries,
        ({unrelated: {"2026-01-01": 500.0}}, AssignsSocialSecuritySeries),
    ):
        # Each private copy is garbage once its simulation goes; free it first.
        gc.collect()
        parent, branch, tree = parent_and_branch()
        with pytest.raises(ValueError, match="Reform the national total"):
            parent.apply_reform(refused)
        assert parent.tax_benefit_system.__dict__["shared_parameters"] is not tree
        assert branch.tax_benefit_system.__dict__["shared_parameters"] is tree
        for path, values in expected.items():
            assert _history(branch, path) == values, (refused, path)
        assert branch.calculate("age", 2026)[0] == 70
        # The parent's view holds what it kept (a tuple's first member sets
        # the index); the branch's view, read after it, the shared tree's.
        viewed = _viewed(parent.tax_benefit_system, unrelated, "2026-01-01")
        if isinstance(refused, tuple):
            assert viewed == 500.0
        assert _viewed(branch.tax_benefit_system, unrelated, "2026-01-01") == (
            _value(unrelated, 2026, tree)
        )
    gc.collect()


@pytest.mark.parametrize("modifier", ["assignment", "dictionary"])
def test_modify_parameters_refuses_a_write_to_a_series_and_leaves_the_lender_alone(
    modifier,
):
    """``modify_parameters`` on a policy that borrows the default tree copies
    the tree before the modifier runs, so the default system keeps the series
    and its total whatever the modifier does. An assignment to
    ``values_list`` marks nothing modified, so the series are compared
    instead. A dictionary that names a series is refused by key before it
    sets anything, so the copy keeps the values of the total it also names.
    Either way the copy's series are rebuilt from the totals it holds."""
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
    lender_tree = system.parameters
    policy = share_spm_policy(system)
    with pytest.raises(ValueError, match="Reform the national total"):
        policy.modify_parameters(reform)
    assert system.parameters is lender_tree
    assert history(system.parameters) == expected
    assert history(system.parameters, SOI_EMPLOYMENT) == total
    assert policy.__dict__["shared_parameters"] is not lender_tree
    assert history(policy.parameters, SOI_EMPLOYMENT) == total
    check_per_capita_series_is_current(policy.parameters, SOI_EMPLOYMENT, "2027-01-01")
    gc.collect()


def test_modify_parameters_inside_a_reform_leaves_an_earlier_write_for_the_check():
    """A ``modify_parameters`` inside a reform leaves the series to the
    rebuild after the whole reform, so an assignment the reform made before
    it is still there when the check around the reform compares, and the
    reform is refused rather than having its write rebuilt away. The reform
    wrote to the policy's private copy, which the policy keeps with its valid
    change; the shared tree keeps its values."""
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
        with pytest.raises(ValueError, match="Reform the national total") as refused:
            apply_refusing_series_writes(policy, None, reform)
    assert refused.value.written == {series_path: SOI_EMPLOYMENT}
    assert policy.__dict__["shared_parameters"] is not shared
    assert _value("gov.ssa.uprating", 2027, policy.parameters) == 600.0
    assert history(shared) == expected
    assert history(system.parameters) == expected
    assert _open_series_checks(policy) == 0
    gc.collect()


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


def test_a_refused_reform_on_a_tree_the_simulation_owns_undoes_nothing():
    """A simulation that owns its tree keeps every parameter change a refused
    reform made, and is discarded after it. Its parameters still read
    consistently: each series is rebuilt from the totals and population the
    tree keeps, as after a reform that applies. It drops the results it
    computed before the reform, so it calculates under the changes it keeps.
    Nothing outside it reads that tree, and the default system keeps its
    values."""
    simulation = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    simulation.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    series = per_capita_path(SOI_SOCIAL_SECURITY)

    def parameters():
        return simulation.tax_benefit_system.parameters

    assert not tree_is_shared(parameters())
    default = {
        path: _values_at(system.parameters, path)
        for path in (series, SOI_EMPLOYMENT, STANDARD_DEDUCTION, "gov.ssa.uprating")
    }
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
        for total in (SOI_SOCIAL_SECURITY, SOI_EMPLOYMENT):
            check_per_capita_series_is_current(parameters(), total, "2027-01-01")
    assert _value("gov.ssa.uprating", 2027, parameters()) == 600.0
    assert _value(SOI_EMPLOYMENT, 2027, parameters()) == 2 * employment
    assert simulation.calculate("basic_standard_deduction", 2026)[0] == 1.0
    for path, values in default.items():
        assert _values_at(system.parameters, path) == values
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


@pytest.mark.parametrize("built", [False, True])
def test_a_refused_write_to_a_tree_the_policy_owns_is_not_undone(built):
    """Nothing is put back: the tree keeps the reform's change to another
    total, and a policy that has not built its series keeps the write too.
    On a built policy the check rebuilds every series from the totals and
    population the tree keeps, as after a reform that applies, so each holds
    its total over population again."""
    tree = _toy_tree()
    policy = _ToyPolicy(tree)
    if built:
        policy._per_capita_uprating_built = True
        policy.variables = {}

    def assign():
        _find(policy.parameters, TOY_OTHER).update(
            start=instant("2025-01-01"), value=110.0
        )
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0

    with pytest.raises(DerivedSeriesWriteError) as refused:
        apply_refusing_series_writes(policy, None, assign)
    assert refused.value.written == {TOY_SERIES: TOY_TOTAL}
    assert policy.parameters is tree
    assert _find(tree, TOY_OTHER)("2025-01-01") == 110.0
    if built:
        for total in (TOY_TOTAL, TOY_OTHER):
            check_per_capita_series_is_current(tree, total, "2025-01-01")
    else:
        assert _find(tree, TOY_SERIES)("2025-01-01") == 1.0
        assert _find(tree, TOY_OTHER_SERIES)("2025-01-01") == 55.0 / 11.0


def test_a_modifier_returning_another_tree_is_checked():
    """The tree the modifier replaced keeps its values; the policy keeps the
    tree the modifier returned."""
    tree = _toy_tree()
    expected = _toy_history(tree)
    policy = _ToyPolicy(tree)

    def replace():
        copied = tree.clone()
        _find(copied, TOY_SERIES).values_list[0].value = 1.0
        policy.parameters = copied

    with pytest.raises(DerivedSeriesWriteError):
        apply_refusing_series_writes(policy, None, replace)
    assert policy.parameters is not tree
    assert _toy_history(tree) == expected


def test_a_refused_write_to_a_shared_tree_reaches_only_the_policys_copy():
    """A policy that borrows a shared tree writes to a private copy taken
    when the reform first reads its parameters. A refused write stays in that
    copy, which the policy keeps; the shared tree keeps its values and its
    readers keep their cached views."""
    tree = mark_tree_shared(_toy_tree())
    expected = _toy_history(tree)
    policy = with_parameter_barrier(_ToyPolicy(tree))
    lenders_views = policy._parameters_at_instant_cache
    view = object()
    lenders_views[instant("2025-01-01")] = view

    def assign():
        # Read with the barrier armed, so it copies the tree first.
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0

    with policy.detaching_parameters():
        with pytest.raises(DerivedSeriesWriteError):
            apply_refusing_series_writes(policy, None, assign)
    copied = policy.__dict__["shared_parameters"]
    assert copied is not tree
    assert _find(copied, TOY_SERIES)("2025-01-01") == 1.0
    assert _toy_history(tree) == expected
    assert policy._parameters_at_instant_cache is not lenders_views
    assert lenders_views == {instant("2025-01-01"): view}


def test_a_write_before_an_inner_check_is_found_by_the_outer_one():
    """A check inside a reform compares the series with the state it finds,
    after a write the reform made before it, so it passes; the check around
    the whole reform still finds the write and refuses the reform."""
    policy = _ToyPolicy(_toy_tree())

    def reform():
        _find(policy.parameters, TOY_SERIES).values_list[0].value = 1.0
        apply_refusing_series_writes(policy, None, lambda: None)

    with pytest.raises(DerivedSeriesWriteError) as refused:
        apply_refusing_series_writes(policy, None, reform)
    assert refused.value.written == {TOY_SERIES: TOY_TOTAL}


def test_an_inner_refusal_names_every_series_the_reform_wrote():
    """When a check inside the reform refuses one series, the check around
    the reform names every series the reform wrote, not only the one the
    inner check named."""
    policy = _ToyPolicy(_toy_tree())

    def reform():
        _find(policy.parameters, TOY_SERIES).update(
            start=instant("2024-01-01"), value=1.0
        )
        # Refused by key before it writes; it names only the other series.
        apply_refusing_series_writes(
            policy, {TOY_OTHER_SERIES: {"2025-01-01": 1.0}}, lambda: None
        )

    with pytest.raises(DerivedSeriesWriteError) as refused:
        apply_refusing_series_writes(policy, None, reform)
    assert refused.value.written == {TOY_SERIES: TOY_TOTAL, TOY_OTHER_SERIES: TOY_OTHER}
    assert _open_series_checks(policy) == 0


def test_a_series_marked_at_the_value_it_had_is_a_write_on_a_built_system():
    """On a built system a series the reform marks with ``Parameter.update``
    is a write even at the value it had, as a supplied system's check
    (``refuse_direct_writes``) would find it. A mark from before the reform
    is not the reform's."""
    tree = _toy_tree()
    policy = _ToyPolicy(tree)
    policy._per_capita_uprating_built = True
    before = per_capita_series_state(tree)
    series = _find(tree, TOY_SERIES)
    latest = series.values_list[0]
    series.update(start=instant(latest.instant_str), value=latest.value)
    assert written_per_capita_series(tree, before) == {}
    assert _written_series(policy, tree, before) == {TOY_SERIES: TOY_TOTAL}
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


@pytest.mark.parametrize("kind", ["own", "assigned", "shared"])
def test_a_refresh_rebuilds_its_own_tree_and_refuses_another(monkeypatch, kind):
    """A tree put in place of a shared one gets back a series an input reads,
    though the tree it replaced is shared, if the system put it in place
    itself (core's copy of a baseline tree that
    ``SharedParameterPolicy.modify_parameters`` vetted, say). Any other tree
    was assigned by the reform and may be another system's, marked shared or
    not: the refresh refuses it before it rebuilds anything, so neither tree
    gains a series."""
    economic_assumptions = importlib.import_module(
        "policyengine_us.data.economic_assumptions"
    )
    monkeypatch.setattr(economic_assumptions, "MICRODATA_UPRATING_OVERRIDES", {})
    policy = with_parameter_barrier(_ToyPolicy(_spending_tree()))
    policy._per_capita_uprating_built = True
    policy.variables = {"reads_the_series": _StubInput(per_capita_path(SPENDING_TOTAL))}
    before = policy.__dict__["shared_parameters"]
    mark_tree_shared(before)
    replaced = _spending_tree()
    if kind == "shared":
        mark_tree_shared(replaced)
    policy.parameters = replaced
    if kind == "own":
        record_own_tree(policy, replaced)
        assert refresh_per_capita_series_after_reform(policy, before) is True
        assert _find(replaced, per_capita_path(SPENDING_TOTAL)) is not None
    else:
        with pytest.raises(ForeignParameterTreeError):
            refresh_per_capita_series_after_reform(policy, before)
        assert _find(replaced, per_capita_path(SPENDING_TOTAL)) is None
    assert policy.__dict__["shared_parameters"] is replaced
    assert _find(before, per_capita_path(SPENDING_TOTAL)) is None


def _values_at(tree, path):
    """A parameter's dated values in ``tree``, latest first."""
    node = get_parameter(tree, path)
    return [(entry.instant_str, entry.value) for entry in node.values_list]


def _viewed(policy, path, date):
    """``path``'s value in ``policy``'s parameter view at ``date``, which a
    calculation reads (``get_parameters_at_instant``), not its tree."""
    node = policy.get_parameters_at_instant(date)
    for name in path.split("."):
        node = node[name]
    return node


class _SetsDeductionThenAssignsSeries(Reform):
    """Sets the deduction with ``Parameter.update``, then assigns a derived
    series, so the check around the reform finds the write after ``apply``
    returns."""

    def apply(self):
        self.parameters.get_child(STANDARD_DEDUCTION).update(
            start=instant("2026-01-01"), value=1.0
        )
        AssignsSocialSecuritySeries.apply(self)


class _SetsDeductionThenFails(Reform):
    def apply(self):
        self.modify_parameters({STANDARD_DEDUCTION: {"2026-01-01": 1.0}})
        raise RuntimeError("fails after a valid change")


def test_a_refused_reform_on_a_simulation_sharing_the_default_tree_leaves_it_alone():
    """A simulation built with no reform borrows the default system's tree,
    and a reform it applies reaches that tree only through a private copy.
    A reform whose ``modify_parameters`` call writes a derived series is
    refused inside its ``apply``, before core rebinds or clears anything; the
    default system keeps its tree and every value, and a new simulation
    calculates as before. The refused simulation keeps its copy, with the
    reform's change to the deduction, and calculates under it at once rather
    than return what it calculated before the reform."""
    paths = (per_capita_path(SOI_SOCIAL_SECURITY), STANDARD_DEDUCTION)
    situation = {"people": {"you": {"age": {2026: 40}}}}
    lender_tree = system.parameters
    expected = {path: _values_at(lender_tree, path) for path in paths}
    simulation = Simulation(situation=situation)
    assert simulation.tax_benefit_system.__dict__["shared_parameters"] is lender_tree
    deduction = simulation.calculate("basic_standard_deduction", 2026)[0]
    assert deduction != 1.0
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        simulation.apply_reform(_DeductionAndSeries)
    assert system.parameters is lender_tree
    for path, values in expected.items():
        assert _values_at(system.parameters, path) == values, path
    fresh = Simulation(situation=situation)
    assert fresh.calculate("basic_standard_deduction", 2026)[0] == deduction
    assert (
        simulation.tax_benefit_system.__dict__["shared_parameters"] is not lender_tree
    )
    assert simulation.calculate("basic_standard_deduction", 2026)[0] == 1.0
    gc.collect()


def test_a_refused_reform_on_a_branch_leaves_its_parent_alone():
    """Making a branch marks the tree it shares with its parent shared, so a
    reform the branch applies writes only to the branch's private copy. A
    reform that writes a derived series is refused; the parent keeps its
    tree, every value in it and what it calculates, and the branch keeps its
    copy and calculates under it."""
    parent = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    # The parent now owns its tree, until the branch shares it.
    parent.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    branch = parent.get_branch("scenario")
    tree = parent.tax_benefit_system.__dict__["shared_parameters"]
    assert branch.tax_benefit_system.__dict__["shared_parameters"] is tree
    paths = (
        per_capita_path(SOI_SOCIAL_SECURITY),
        STANDARD_DEDUCTION,
        "gov.ssa.uprating",
    )
    expected = {path: _values_at(tree, path) for path in paths}
    deduction = parent.calculate("basic_standard_deduction", 2026)[0]
    assert deduction != 1.0
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        branch.apply_reform(_SetsDeductionThenAssignsSeries)
    assert parent.tax_benefit_system.__dict__["shared_parameters"] is tree
    for path, values in expected.items():
        assert _values_at(tree, path) == values, path
    assert parent.calculate("basic_standard_deduction", 2026)[0] == deduction
    assert branch.tax_benefit_system.__dict__["shared_parameters"] is not tree
    assert branch.calculate("basic_standard_deduction", 2026)[0] == 1.0
    # The parent's view is read afresh, after the branch cached its own.
    viewed = _viewed(parent.tax_benefit_system, STANDARD_DEDUCTION, "2026-01-01")
    assert viewed == _value(STANDARD_DEDUCTION, 2026, tree) != 1.0
    gc.collect()


def test_a_refused_modifier_on_a_branch_leaves_its_parent_alone():
    """A branch's own ``modify_parameters`` copies the tree it shares with its
    parent before the modifier runs. A modifier that sets the deduction and
    assigns a derived series is refused. The parent keeps its tree, every
    value in it, its parameter view and what it calculates, and the
    module-level system keeps its values; the branch keeps its copy."""
    parent = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    # The parent now owns its tree, until the branch shares it.
    parent.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    branch = parent.get_branch("scenario")
    tree = parent.tax_benefit_system.__dict__["shared_parameters"]
    assert branch.tax_benefit_system.__dict__["shared_parameters"] is tree
    series = per_capita_path(SOI_SOCIAL_SECURITY)
    paths = (series, STANDARD_DEDUCTION, "gov.ssa.uprating")
    expected = {path: _values_at(tree, path) for path in paths}
    lender = {path: _values_at(system.parameters, path) for path in paths}
    deduction = parent.calculate("basic_standard_deduction", 2026)[0]
    assert deduction != 1.0

    def modifier(parameters):
        parameters.get_child(STANDARD_DEDUCTION).update(
            start=instant("2026-01-01"), value=1.0
        )
        parameters.get_child(series).values_list[0].value = 1.0
        return parameters

    with pytest.raises(DerivedSeriesWriteError) as refused:
        branch.tax_benefit_system.modify_parameters(modifier)
    assert refused.value.written == {series: SOI_SOCIAL_SECURITY}
    assert parent.tax_benefit_system.__dict__["shared_parameters"] is tree
    for path, values in expected.items():
        assert _values_at(tree, path) == values, path
    for path, values in lender.items():
        assert _values_at(system.parameters, path) == values, path
    assert branch.tax_benefit_system.__dict__["shared_parameters"] is not tree
    assert _viewed(branch.tax_benefit_system, STANDARD_DEDUCTION, "2026-01-01") == 1.0
    viewed = _viewed(parent.tax_benefit_system, STANDARD_DEDUCTION, "2026-01-01")
    assert viewed == _value(STANDARD_DEDUCTION, 2026, tree) != 1.0
    assert parent.calculate("basic_standard_deduction", 2026)[0] == deduction
    gc.collect()


def test_a_refused_modifier_on_a_borrowed_tree_leaves_the_lender_alone():
    """``modify_parameters`` on a policy that borrows the default tree copies
    the tree before the modifier runs, as a simulation's reform does. A
    modifier that sets the COLA index and assigns the AGI per-capita series
    raises; the policy keeps its copy with the index it set, as a simulation
    keeps a refused reform's changes, and that copy's series are rebuilt from
    its totals. The default system keeps its tree and both values."""
    series = per_capita_path(CBO_AGI)
    lender_tree = system.parameters
    expected = {
        path: _values_at(lender_tree, path) for path in (series, "gov.ssa.uprating")
    }
    policy = share_spm_policy(system)

    def modifier(parameters):
        parameters.gov.ssa.uprating.update(start=instant("2027-01-01"), value=500.0)
        parameters.get_child(series).values_list[0].value = 1.0
        return parameters

    with pytest.raises(DerivedSeriesWriteError) as refused:
        policy.modify_parameters(modifier)
    assert refused.value.written == {series: CBO_AGI}
    assert system.parameters is lender_tree
    for path, values in expected.items():
        assert _values_at(system.parameters, path) == values, path
    assert policy.__dict__["shared_parameters"] is not lender_tree
    assert _value("gov.ssa.uprating", 2027, policy.parameters) == 500.0
    check_per_capita_series_is_current(policy.parameters, CBO_AGI, "2027-01-01")
    gc.collect()


def test_a_reform_that_fails_after_it_began_leaves_no_stale_calculation():
    """A reform that changes a parameter and then fails for a reason of its
    own keeps the change, as core leaves it. The simulation rebinds its
    holders and drops what it calculated before, so its next calculation
    reads the change without another reform in between; the default system
    keeps its value."""
    situation = {"people": {"you": {"age": {2026: 40}}}}
    simulation = Simulation(situation=situation)
    deduction = simulation.calculate("basic_standard_deduction", 2026)[0]
    assert deduction != 1.0
    with pytest.raises(RuntimeError, match="after a valid change"):
        simulation.apply_reform(_SetsDeductionThenFails)
    parameters = simulation.tax_benefit_system.parameters
    assert _value(STANDARD_DEDUCTION, 2026, parameters) == 1.0
    assert simulation.calculate("basic_standard_deduction", 2026)[0] == 1.0
    fresh = Simulation(situation=situation)
    assert fresh.calculate("basic_standard_deduction", 2026)[0] == deduction
    gc.collect()


def test_a_failed_reform_drops_the_parameter_views_of_the_tree_it_wrote():
    """A cached parameter view keeps a child's value once read, so after a
    reform that wrote in place and then failed, the policy's views are
    dropped. A policy that still borrows the shared tree it held wrote
    nothing to it, and keeps the lender's views."""
    at = instant("2025-01-01")
    view = object()
    owned = _ToyPolicy(_toy_tree())
    owned._parameters_at_instant_cache[at] = view

    def fails_after_a_write():
        _find(owned.parameters, TOY_TOTAL).update(start=at, value=220.0)
        raise RuntimeError("fails after a write")

    with pytest.raises(RuntimeError, match="after a write"):
        apply_refusing_series_writes(owned, None, fails_after_a_write)
    assert owned._parameters_at_instant_cache == {}

    borrowing = with_parameter_barrier(_ToyPolicy(mark_tree_shared(_toy_tree())))
    borrowing._parameters_at_instant_cache[at] = view

    def fails_before_reading():
        raise RuntimeError("fails before reading")

    with borrowing.detaching_parameters():
        with pytest.raises(RuntimeError, match="before reading"):
            apply_refusing_series_writes(borrowing, None, fails_before_reading)
    assert borrowing._parameters_at_instant_cache == {at: view}


def _unmark(tree, path=TOY_SERIES):
    del _find(tree, path).metadata[DERIVED_FROM]


def _put_plain_parameter(tree, path=TOY_SERIES, values=None):
    from policyengine_core.parameters import Parameter

    parent_path, _, name = path.rpartition(".")
    parent = _find(tree, parent_path)
    del parent.children[name]
    plain = Parameter(path, {"values": values or {"2024-01-01": 1.0}})
    parent.add_child(name, plain)


def test_a_series_a_reform_unmarks_is_a_write_at_any_value():
    """The checks, the rebuild and the extension's freshness check find a
    series by its ``derived_from`` mark. A reform that removes the mark
    leaves a value none of them sees as a series, so it counts as a write,
    even where the values are still the series' own."""
    tree = _toy_tree()
    before = per_capita_series_state(tree)
    _unmark(tree)
    assert TOY_SERIES not in derived_per_capita_series(tree)
    assert written_per_capita_series(tree, before) == {TOY_SERIES: TOY_TOTAL}
    _find(tree, TOY_SERIES).values_list[0].value = 1.0
    assert written_per_capita_series(tree, before) == {TOY_SERIES: TOY_TOTAL}


def test_an_unmarked_parameter_put_at_a_series_path_is_a_write():
    """A plain parameter in place of a series is a write, even one that holds
    the series' values. A series rebuilt from its total, which carries the
    mark, is not."""
    tree = _toy_tree()
    values = dict(_toy_history(tree))
    before = per_capita_series_state(tree)
    _add_per_capita_parameter(tree, TOY_TOTAL)
    assert written_per_capita_series(tree, before) == {}
    _put_plain_parameter(tree, values=values)
    assert dict(_toy_history(tree)) == values
    assert written_per_capita_series(tree, before) == {TOY_SERIES: TOY_TOTAL}


def test_a_series_path_a_reform_leaves_empty_is_not_a_write():
    """Core's ``Reform.modify_parameters`` can install a tree that lacks a
    series the reform's own tree held. That is not a write: the rebuild after
    the reform puts back a series an input reads."""
    tree = _toy_tree()
    before = per_capita_series_state(tree)
    del _find(tree, "calibration.gov.cbo").children["toy_total_per_capita"]
    assert _find(tree, TOY_SERIES) is None
    assert written_per_capita_series(tree, before) == {}


@pytest.mark.parametrize(
    "displace", [_unmark, _put_plain_parameter], ids=["unmarked", "plain parameter"]
)
def test_a_reform_that_displaces_a_series_is_refused_and_the_shared_tree_kept(
    displace,
):
    """The check around a reform refuses it, on a tree the policy owns and on
    a shared one. On a shared tree the reform reaches only the policy's
    private copy, so the tree it shared keeps its marked series and values."""
    policy = _ToyPolicy(_toy_tree())
    with pytest.raises(DerivedSeriesWriteError) as refused:
        apply_refusing_series_writes(policy, None, lambda: displace(policy.parameters))
    assert refused.value.written == {TOY_SERIES: TOY_TOTAL}

    shared = mark_tree_shared(_toy_tree())
    expected = _toy_history(shared)
    sharer = with_parameter_barrier(_ToyPolicy(shared))
    with sharer.detaching_parameters():
        with pytest.raises(DerivedSeriesWriteError):
            apply_refusing_series_writes(
                sharer, None, lambda: displace(sharer.parameters)
            )
    assert _find(shared, TOY_SERIES).metadata[DERIVED_FROM] == TOY_TOTAL
    assert _toy_history(shared) == expected


AGI_SERIES = per_capita_path(CBO_AGI)


def _unmark_agi_series(parameters):
    series = parameters.get_child(AGI_SERIES)
    del series.metadata[DERIVED_FROM]
    series.update(start=instant(AGI_AT), value=1.0)
    return parameters


def _put_plain_agi_series(parameters):
    from policyengine_core.parameters import Parameter

    parent_path, _, name = AGI_SERIES.rpartition(".")
    parent = parameters.get_child(parent_path)
    del parent.children[name]
    parent.add_child(name, Parameter(AGI_SERIES, {"values": {"2015-01-01": 1.0}}))
    return parameters


class _UnmarksAgiSeries(Reform):
    def apply(self):
        _unmark_agi_series(self.parameters)


class _PutsPlainAgiSeries(Reform):
    def apply(self):
        _put_plain_agi_series(self.parameters)


@pytest.mark.parametrize("entry", ["construction", "apply_reform", "modify_parameters"])
@pytest.mark.parametrize(
    "modifier, reform",
    [
        pytest.param(_unmark_agi_series, _UnmarksAgiSeries, id="unmarked"),
        pytest.param(_put_plain_agi_series, _PutsPlainAgiSeries, id="plain"),
    ],
)
def test_a_reform_that_displaces_the_agi_series_raises_on_every_path(
    entry, modifier, reform
):
    """A reform that removes the AGI per-capita series' mark, or puts a plain
    parameter at its path, sets a value no rebuild replaces and no check
    would see. It is refused like any other write to the series: while the
    system is built, by ``apply_reform`` after construction and by
    ``modify_parameters``. The default system that lends its tree keeps its
    marked series and values, and so does a branch sharing that tree."""
    default = _value(AGI_SERIES, 2027)
    situation = {"people": {"you": {}}}
    if entry == "construction":
        with pytest.raises(DerivedSeriesWriteError):
            Simulation(situation=situation, reform=reform)
    elif entry == "apply_reform":
        parent = Simulation(situation=situation)
        branch = parent.get_branch("scenario")
        with pytest.raises(DerivedSeriesWriteError):
            parent.apply_reform(reform)
        tree = branch.tax_benefit_system.__dict__["shared_parameters"]
        assert get_parameter(tree, AGI_SERIES).metadata[DERIVED_FROM] == CBO_AGI
        assert _value(AGI_SERIES, 2027, tree) == default
    else:
        with pytest.raises(DerivedSeriesWriteError):
            share_spm_policy(system).modify_parameters(modifier)
    lender = system.parameters.get_child(AGI_SERIES)
    assert lender.metadata[DERIVED_FROM] == CBO_AGI
    assert _value(AGI_SERIES, 2027) == default


SSA_INDEX = "gov.ssa.uprating"


def _history_of(parameters, path):
    return [
        (entry.instant_str, entry.value)
        for entry in get_parameter(parameters, path).values_list
    ]


class _NestedTotalAndPopulation(Reform):
    """Reforms the AGI total through a nested ``apply_reform_set``, then the
    population directly."""

    def apply(self):
        self.apply_reform_set({CBO_AGI: {AGI_AT: 3e13}})
        _set_population(self.parameters)


class _NestedTupleTotalAndPopulation(Reform):
    """As ``_NestedTotalAndPopulation``, with the total in a nested tuple."""

    def apply(self):
        self.apply_reform_set(({CBO_AGI: {AGI_AT: 3e13}},))
        _set_population(self.parameters)


class _NestedHidesWrite(Reform):
    """Assigns the AGI per-capita series, which marks nothing, then makes an
    unrelated change through a nested ``apply_reform_set``."""

    def apply(self):
        series = self.parameters.get_child(per_capita_path(CBO_AGI))
        series.values_list[0].value = 1.0
        self.apply_reform_set({SSA_INDEX: {AGI_AT: 600.0}})


@pytest.mark.parametrize(
    "path, reform",
    [
        ("built", _NestedTotalAndPopulation),
        ("built", _NestedTupleTotalAndPopulation),
        ("construction", _NestedTotalAndPopulation),
    ],
)
def test_a_nested_apply_reform_set_leaves_the_series_to_the_outer_reform(path, reform):
    """An ``apply_reform_set`` inside a reform leaves the series to the
    rebuild after the whole reform, as ``modify_parameters`` does. A total it
    sets and a population the reform sets afterwards never look like a write
    to a series, and the series end at the new total over the new population.
    The lender's tree keeps its values."""
    watched = (per_capita_path(CBO_AGI), CBO_AGI, POPULATION_PATH)
    expected = {p: _history_of(system.parameters, p) for p in watched}
    if path == "built":
        policy = share_spm_policy(system)
        policy.apply_reform_set(reform)
        assert _open_series_checks(policy) == 0
        parameters = policy.parameters
    else:
        parameters = system.derive_reform_system(reform).parameters
    assert _value(per_capita_path(CBO_AGI), 2027, parameters) == pytest.approx(
        3e13 / 4e8, rel=1e-12
    )
    for p, history in expected.items():
        assert _history_of(system.parameters, p) == history, p
    gc.collect()


@pytest.mark.parametrize("path", ["built", "construction"])
def test_a_nested_apply_reform_set_leaves_an_earlier_write_for_the_check(path):
    """An ``apply_reform_set`` inside a reform does not rebuild the series, so
    an assignment the reform made before it is still there when the check
    around the whole reform compares, and the reform is refused rather than
    having its write rebuilt away. The lender keeps its tree and values."""
    watched = (per_capita_path(CBO_AGI), SSA_INDEX)
    expected = {p: _history_of(system.parameters, p) for p in watched}
    lender_tree = system.parameters
    policy = share_spm_policy(system) if path == "built" else None
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        if policy is not None:
            policy.apply_reform_set(_NestedHidesWrite)
        else:
            system.derive_reform_system(_NestedHidesWrite)
    if policy is not None:
        assert _open_series_checks(policy) == 0
    assert system.parameters is lender_tree
    for p, history in expected.items():
        assert _history_of(system.parameters, p) == history, p
    gc.collect()


def test_a_tuple_applied_to_a_built_system_rebuilds_the_series_between_members():
    """A tuple opens no check of its own, so each member is a whole reform
    and the series are rebuilt after it: a later member reads the series an
    earlier one moved, as during construction."""
    policy = share_spm_policy(system)
    policy.apply_reform_set(
        ({CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}}, _SetSsaIndexFromAgiPerCapita)
    )
    expected = 2 * _value(CBO_AGI, 2027) / _value(POPULATION_PATH, 2027)
    parameters = policy.parameters
    assert _value(per_capita_path(CBO_AGI), 2027, parameters) == pytest.approx(
        expected, rel=1e-12
    )
    assert _value(SSA_INDEX, 2027, parameters) == pytest.approx(
        expected / 100, rel=1e-12
    )
    gc.collect()


@pytest.mark.parametrize(
    "refused",
    [
        {per_capita_path(CBO_AGI): {AGI_AT: 1.0}},
        Reform.from_dict({per_capita_path(CBO_AGI): {AGI_AT: 1.0}}),
    ],
    ids=["dictionary", "from_dict"],
)
def test_a_tuple_naming_a_series_is_refused_before_any_member_applies(refused):
    """A reform dictionary in any member of a tuple that names a derived
    series is refused by key before the first member applies, so the policy
    never takes a private copy of the tree it borrows."""
    policy = share_spm_policy(system)
    shared = policy.__dict__["shared_parameters"]
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        policy.apply_reform_set(({SSA_INDEX: {AGI_AT: 500.0}}, refused))
    assert policy.__dict__["shared_parameters"] is shared
    assert _value(SSA_INDEX, 2027, policy.parameters) == _value(SSA_INDEX, 2027)
    assert _open_series_checks(policy) == 0


def test_the_extension_preview_rebuilds_the_series_between_tuple_members():
    """The copy that ages a supplied system's data under a tuple applies it as
    the simulation's own system does afterwards: each member is a whole
    reform, so a later member reads the series an earlier one moved."""
    extension = dataset_extension_system(
        system,
        ({CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}}, _SetSsaIndexFromAgiPerCapita),
        True,
        "2024-01-01",
    )
    expected = 2 * _value(CBO_AGI, 2027) / _value(POPULATION_PATH, 2027)
    assert _value(SSA_INDEX, 2027, extension.parameters) == pytest.approx(
        expected / 100, rel=1e-12
    )
    gc.collect()


def test_a_branch_keeps_a_series_no_input_reads_through_a_core_tree_replacement():
    """A branch shares its parent's variable registry but can hold another
    tree. The parent moves its input off the income-tax total, so no input
    reads that total's series when the branch's reform reaches core's
    ``Reform.modify_parameters``, which installs a copy of the supplied
    instance's baseline tree without the series. The refresh after that
    reform still puts the series on the copy, so when the parent points the
    input back at the series, the branch can uprate it too."""

    class income_tax_reform_input(Variable):
        uprating = CPI_U

    class MovesInputToCpi(Reform):
        def apply(self):
            self.update_variable(income_tax_reform_input)

    instance = DeclaresBothInputs(system)
    expected = per_capita_path(INCOME_TAX_TOTAL)
    parent = Simulation(situation={"people": {"you": {}}}, tax_benefit_system=instance)
    parent.apply_reform(MovesInputToCpi)
    branch = parent.get_branch("scenario")
    branch.apply_reform(KeepsParametersThroughCore)
    branch_tree = branch.tax_benefit_system.parameters
    assert branch_tree is not parent.tax_benefit_system.parameters
    assert branch.tax_benefit_system.variables["income_tax_reform_input"].uprating == (
        CPI_U
    )
    assert _find(branch_tree, expected) is not None
    parent.apply_reform(DeclaresBothInputs)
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
    assert _find(system.parameters, expected) is None


def test_a_refresh_puts_back_every_series_a_replaced_tree_held(monkeypatch):
    """After a reform that put another tree in place, the refresh rebuilds on
    that tree each series the replaced tree held, from the new tree's total,
    though no input reads it. It adds none for a total the new tree lacks,
    none the replaced tree did not hold, and leaves the replaced tree alone."""
    from policyengine_core.parameters import ParameterNode

    economic_assumptions = importlib.import_module(
        "policyengine_us.data.economic_assumptions"
    )
    monkeypatch.setattr(economic_assumptions, "MICRODATA_UPRATING_OVERRIDES", {})
    extra = "calibration.gov.cbo.toy_extra"
    before = _toy_tree()
    expected = _toy_history(before)
    policy = with_parameter_barrier(_ToyPolicy(before))
    policy._per_capita_uprating_built = True
    policy.variables = {}
    # Core's copy of a baseline tree, which the system put in place itself
    # (``own_installed_tree``).
    replacement = ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "cbo": {
                        "toy_total": {
                            "values": {"2024-01-01": 100.0, "2025-01-01": 220.0}
                        },
                        "toy_extra": {"values": {"2024-01-01": 30.0}},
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
    policy.parameters = replacement
    record_own_tree(policy, replacement)
    assert refresh_per_capita_series_after_reform(policy, before) is True
    series = _find(replacement, TOY_SERIES)
    assert series.metadata[DERIVED_FROM] == TOY_TOTAL
    assert series("2025-01-01") == pytest.approx(20.0)
    assert _find(replacement, TOY_OTHER_SERIES) is None
    assert _find(replacement, per_capita_path(extra)) is None
    assert _toy_history(before) == expected


def _supplied_instance_doubling_agi():
    """A core ``Reform`` instance that doubles the 2027 AGI total. Core builds
    it without rebuilding the AGI per-capita series, which stays stale."""
    return Reform.from_dict(
        {CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}}, country_id="us"
    )(system)


def test_a_reform_passed_with_a_supplied_core_instance_reads_its_rebuilt_series():
    """A household ``Simulation`` rebuilds a supplied core instance's stale
    series on its own copy before core applies ``reform=``, as
    ``Microsimulation`` does. So a reform that reads the AGI per-capita series
    reads the series the simulation calculates with, and the caller's
    instance keeps its own."""
    default_total = _value(CBO_AGI, 2027)
    supplied = _supplied_instance_doubling_agi()
    simulation = Simulation(
        situation={"people": {"you": {}}},
        tax_benefit_system=supplied,
        reform=_SetSsaIndexFromAgiPerCapita,
    )
    parameters = simulation.tax_benefit_system.parameters
    per_capita = _value(per_capita_path(CBO_AGI), 2027, parameters)
    assert per_capita == pytest.approx(
        2 * default_total / _value(POPULATION_PATH, 2027), rel=1e-12
    )
    assert _value("gov.ssa.uprating", 2027, parameters) == pytest.approx(
        per_capita / 100, rel=1e-12
    )
    assert stale_per_capita_series(supplied.parameters) == [per_capita_path(CBO_AGI)]
    assert _value(CBO_AGI, 2027) == default_total


class _ToyCoreInstance(Reform):
    """A core ``Reform`` instance on a toy tree. ``Reform.__init__`` needs a
    whole system, so this sets only what core's ``apply_reform_set`` and
    ``Reform.modify_parameters`` read."""

    def __init__(self):
        self.baseline = _ToyPolicy(_toy_tree())
        self.parameters = _toy_tree()
        self._parameters_at_instant_cache = {}

    def apply(self):
        pass


class _WritesToySeries(Reform):
    def apply(self):
        _find(self.parameters, TOY_SERIES).update(
            start=instant("2025-01-01"), value=1.0
        )


def _replay(policy, reform):
    """Apply ``reform`` to ``policy`` as a simulation's construction does."""
    before = _series_before_core_replay(policy, reform, True)
    policy.apply_reform_set(reform)
    _refuse_series_written_in_core_replay(policy, before)


def test_a_core_replay_refuses_a_dictionary_naming_a_series_before_any_member():
    """Core applies a tuple passed with a supplied core ``Reform`` instance
    itself. A member dictionary that names a derived series is refused by key
    before any member applies; a tuple that reforms only a total is
    accepted."""
    policy = with_parameter_barrier(_ToyCoreInstance())
    tree = policy.__dict__["shared_parameters"]
    expected = _toy_history(tree)
    applied = []

    class RecordsApplication(Reform):
        def apply(self):
            applied.append(True)

    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        _replay(
            policy,
            (
                RecordsApplication,
                {TOY_SERIES: {"2025-01-01": 1.0}},
                KeepsParametersThroughCore,
            ),
        )
    assert applied == []
    assert policy.__dict__["shared_parameters"] is tree
    assert _toy_history(tree) == expected

    policy = with_parameter_barrier(_ToyCoreInstance())
    _replay(policy, ({TOY_TOTAL: {"2025-01-01": 330.0}}, KeepsParametersThroughCore))


@pytest.mark.parametrize(
    "member",
    [
        pytest.param(lambda values: values, id="dictionary"),
        pytest.param(
            lambda values: Reform.from_dict(values, country_id="us"), id="from_dict"
        ),
    ],
)
def test_a_supplied_core_instance_refuses_a_tuple_naming_a_series_before_it_applies(
    member,
):
    """Core applies a tuple passed as ``reform=`` with a supplied core
    ``Reform`` instance. A member that names a derived series is refused by
    key before any member applies, and the caller's instance and the default
    system keep their series."""
    series = per_capita_path(CBO_AGI)
    default = _value(series, 2027)
    supplied = _supplied_instance_doubling_agi()
    applied = []

    class RecordsApplication(Reform):
        def apply(self):
            applied.append(True)

    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        Simulation(
            situation={"people": {"you": {}}},
            tax_benefit_system=supplied,
            reform=(
                RecordsApplication,
                member({series: {AGI_AT: 1.0}}),
                KeepsParametersThroughCore,
            ),
        )
    assert applied == []
    assert _value(series, 2027, supplied.parameters) == default
    assert _value(series, 2027) == default


def _assigns_through_a_chain(baseline):
    """An instance that assigns a series, built on another instance."""
    return AssignsSocialSecuritySeries(Reform.from_dict({}, country_id="us")(baseline))


def _built_on_one_that_assigns(baseline):
    """An instance that writes nothing, built on one that assigns a series."""
    return Reform.from_dict({}, country_id="us")(AssignsSocialSecuritySeries(baseline))


@pytest.mark.parametrize("with_reform", [False, True], ids=["alone", "with_reform"])
@pytest.mark.parametrize(
    "build, written",
    [
        pytest.param(_UnmarksAgiSeries, AGI_SERIES, id="unmarked"),
        pytest.param(_PutsPlainAgiSeries, AGI_SERIES, id="plain"),
        pytest.param(
            AssignsSocialSecuritySeries,
            per_capita_path(SOI_SOCIAL_SECURITY),
            id="assigned",
        ),
        pytest.param(
            _assigns_through_a_chain,
            per_capita_path(SOI_SOCIAL_SECURITY),
            id="chained",
        ),
        pytest.param(
            _built_on_one_that_assigns,
            per_capita_path(SOI_SOCIAL_SECURITY),
            id="chained_inner",
        ),
    ],
)
def test_a_supplied_instance_that_wrote_a_series_is_refused(
    build, written, with_reform
):
    """A core ``Reform`` instance applies its reform before policyengine-us
    sees it. Removing a series' mark, putting a plain parameter at its path
    or assigning its values marks nothing as ``Parameter.update`` does, so
    the simulation compares the instance's series with those of the system
    it was built from, through any chain of instances, and refuses the
    instance, with or without a reform of its own. The default system keeps
    its series."""
    paths = (AGI_SERIES, per_capita_path(SOI_SOCIAL_SECURITY))
    expected = {path: _values_at(system.parameters, path) for path in paths}
    instance = build(system)
    kwargs = (
        {"reform": {STANDARD_DEDUCTION: {"2026-01-01": 1.0}}} if with_reform else {}
    )
    with pytest.raises(
        DerivedSeriesWriteError, match="Reform the national total"
    ) as refused:
        Simulation(
            situation={"people": {"you": {}}}, tax_benefit_system=instance, **kwargs
        )
    assert written in refused.value.written
    for path, values in expected.items():
        assert _values_at(system.parameters, path) == values, path
    assert system.parameters.get_child(AGI_SERIES).metadata[DERIVED_FROM] == CBO_AGI


def test_a_supplied_instance_that_reformed_only_a_total_is_accepted():
    """An instance that reforms a total leaves its series as they were, so
    they still equal those of the system it was built from: nothing is
    refused, and the simulation rebuilds them from the reformed total."""
    total = 2 * _value(CBO_AGI, 2027)
    instance = Reform.from_dict({CBO_AGI: {AGI_AT: total}}, country_id="us")(system)
    simulation = Simulation(
        situation={"people": {"you": {}}}, tax_benefit_system=instance
    )
    parameters = simulation.tax_benefit_system.parameters
    check_per_capita_series_is_current(parameters, CBO_AGI, AGI_AT)
    assert _value(AGI_SERIES, 2027, parameters) == pytest.approx(
        total / _value(POPULATION_PATH, 2027), rel=1e-12
    )


def test_an_instance_on_one_whose_series_were_rebuilt_is_accepted():
    """Each instance in a chain is compared with the system it was built
    from. An instance whose stale series were rebuilt in place, as the error
    message suggests, is the starting point of one built on it, so a
    population reform on top refuses nothing, and the simulation rebuilds
    the series from both reforms."""
    total = 2 * _value(CBO_AGI, 2027)
    population = 1.1 * _value(POPULATION_PATH, 2027)
    inner = Reform.from_dict({CBO_AGI: {AGI_AT: total}}, country_id="us")(system)
    assert refresh_stale_per_capita_series(inner)
    outer = Reform.from_dict({POPULATION_PATH: {AGI_AT: population}}, country_id="us")(
        inner
    )
    simulation = Simulation(situation={"people": {"you": {}}}, tax_benefit_system=outer)
    parameters = simulation.tax_benefit_system.parameters
    check_per_capita_series_is_current(parameters, CBO_AGI, AGI_AT)
    assert _value(AGI_SERIES, 2027, parameters) == pytest.approx(
        total / population, rel=1e-12
    )


def test_a_read_only_simulation_refuses_a_reform_before_it_changes_anything():
    """Core refuses a reform to a read-only simulation. The refusal comes
    before the steps that follow a failed reform, so the simulation keeps
    its tree, its tracing root and its cached results, its behavioural-
    response measurements included: its next calculation gives the same
    result rather than raising for changed parameters."""
    from policyengine_core.errors.read_only_simulation_error import (
        ReadOnlySimulationError,
    )

    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}}, trace=True
    )
    deduction = simulation.calculate("basic_standard_deduction", 2026)[0]
    policy = simulation.tax_benefit_system
    tree = policy.__dict__["shared_parameters"]
    measurements = {"measured": 1.0}
    simulation.__dict__[BEHAVIORAL_RESPONSE_CACHE_ATTR] = measurements
    simulation.make_read_only()
    with pytest.raises(ReadOnlySimulationError):
        simulation.apply_reform(_SetsDeductionThenAssignsSeries)
    assert policy.__dict__["shared_parameters"] is tree
    assert simulation.__dict__[BEHAVIORAL_RESPONSE_CACHE_ATTR] is measurements
    assert simulation.calculate("basic_standard_deduction", 2026)[0] == deduction


class _FailsBeforeReadingParameters(Reform):
    def apply(self):
        raise RuntimeError("fails before reading any parameter")


def test_a_traced_reform_that_fails_before_reading_parameters_copies_nothing():
    """A reform that fails before it reads a parameter leaves a shared tree
    in place, so the steps after the failure give a traced simulation no new
    tracing root: that would take a private copy of the whole tree."""
    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}}, trace=True
    )
    policy = simulation.tax_benefit_system
    tree = policy.__dict__["shared_parameters"]
    assert tree_is_shared(tree)
    with pytest.raises(RuntimeError, match="before reading"):
        simulation.apply_reform(_FailsBeforeReadingParameters)
    assert policy.__dict__["shared_parameters"] is tree
    assert simulation.calculate("age", 2026)[0] == 40


def test_a_branch_modifier_that_returns_a_clone_is_refused():
    """A standalone ``modify_parameters`` on a branch whose modifier returns a
    fresh clone, here of the module system's tree, rather than the tree it
    is handed is refused, with a message naming that route, before any
    series is rebuilt or added on the clone: the clone still lacks the series
    the branch's tree held, and keeps its own. The parent, which lends the
    branch its tree, and the module system keep their trees and series."""

    class income_tax_reform_input(Variable):
        uprating = CPI_U

    class MovesInputToCpi(Reform):
        def apply(self):
            self.update_variable(income_tax_reform_input)

    expected = per_capita_path(INCOME_TAX_TOTAL)
    parent = Simulation(situation={"people": {"you": {}}}, reform=DeclaresBothInputs)
    parent.apply_reform(MovesInputToCpi)
    branch = parent.get_branch("scenario")
    parent_tree = parent.tax_benefit_system.parameters
    assert _find(parent_tree, expected) is not None
    parent_before = _tree_snapshot(parent_tree)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    clone = system.parameters.clone()
    clone_before = _tree_snapshot(clone)
    with pytest.raises(
        ForeignParameterTreeError,
        match="returned a tree other than the one it was handed",
    ):
        branch.tax_benefit_system.modify_parameters(lambda _: clone)
    assert _find(clone, expected) is None
    assert _tree_snapshot(clone) == clone_before
    assert parent.tax_benefit_system.parameters is parent_tree
    assert _tree_snapshot(parent_tree) == parent_before
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    gc.collect()


def _one_person_dataset():
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_tax_unit_id": [1],
                "person_spm_unit_id": [1],
                "person_family_id": [1],
                "person_marital_unit_id": [1],
                "person_weight": [1.0],
                "age": [40],
            }
        ),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1], "tax_unit_weight": [1.0]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1], "spm_unit_weight": [1.0]}),
        family=pd.DataFrame({"family_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        time_period=BASE_YEAR,
    )


@pytest.mark.parametrize("with_reform", [False, True], ids=["alone", "with_reform"])
@pytest.mark.parametrize(
    "build",
    [
        pytest.param(AssignsSocialSecuritySeries, id="assigned"),
        pytest.param(_built_on_one_that_assigns, id="chained_inner"),
    ],
)
def test_a_microsimulation_refuses_a_supplied_instance_that_wrote_a_series(
    build, with_reform, monkeypatch
):
    """``Microsimulation`` checks a supplied core ``Reform`` instance as
    ``Simulation`` does, before it extends its dataset, so the write never
    reaches the extended years."""
    from policyengine_us import Microsimulation

    economic_assumptions = importlib.import_module(
        "policyengine_us.data.economic_assumptions"
    )
    extended = []
    monkeypatch.setattr(
        economic_assumptions,
        "extend_single_year_dataset",
        lambda *args, **kwargs: extended.append(True),
    )
    written = per_capita_path(SOI_SOCIAL_SECURITY)
    expected = _values_at(system.parameters, written)
    kwargs = (
        {"reform": {STANDARD_DEDUCTION: {"2026-01-01": 1.0}}} if with_reform else {}
    )
    with pytest.raises(
        DerivedSeriesWriteError, match="Reform the national total"
    ) as refused:
        Microsimulation(
            dataset=_one_person_dataset(),
            dataset_end_year=BASE_YEAR,
            tax_benefit_system=build(system),
            **kwargs,
        )
    assert written in refused.value.written
    assert extended == []
    assert _values_at(system.parameters, written) == expected


def test_an_instance_whose_baseline_changed_after_it_was_built_is_refused():
    """An instance is compared with its baseline's series as they are when
    the simulation is built. Rebuilding the baseline's series after the
    instance was built leaves the instance's series equal to neither its
    baseline's nor its own total over population, so the instance is
    refused though it set only the population. Building it again on the
    baseline as it is now is accepted."""
    total = 2 * _value(CBO_AGI, 2027)
    population = 1.1 * _value(POPULATION_PATH, 2027)
    inner = Reform.from_dict({CBO_AGI: {AGI_AT: total}}, country_id="us")(system)

    def on_inner():
        return Reform.from_dict(
            {POPULATION_PATH: {AGI_AT: population}}, country_id="us"
        )(inner)

    outer = on_inner()
    assert refresh_stale_per_capita_series(inner)
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        Simulation(situation={"people": {"you": {}}}, tax_benefit_system=outer)
    simulation = Simulation(
        situation={"people": {"you": {}}}, tax_benefit_system=on_inner()
    )
    parameters = simulation.tax_benefit_system.parameters
    check_per_capita_series_is_current(parameters, CBO_AGI, AGI_AT)


def test_a_system_a_direct_core_call_changed_is_refused_when_supplied_again():
    """A simulation's system whose total was changed by core's own
    ``apply_reform_set``, which rebuilds no series, holds a series that
    equals neither the series of the system it was built from nor its own
    total over population, so supplying it to another simulation is
    refused. Applying the same change with ``Simulation.apply_reform``
    rebuilds the series, and that system is accepted."""
    total = 2 * _value(CBO_AGI, 2027)
    situation = {"people": {"you": {}}}

    def doubled():
        return Simulation(
            situation=situation,
            tax_benefit_system=Reform.from_dict(
                {CBO_AGI: {AGI_AT: total}}, country_id="us"
            )(system),
        )

    direct = doubled().tax_benefit_system
    direct.apply_reform_set({CBO_AGI: {AGI_AT: 1.5 * total}})
    with pytest.raises(DerivedSeriesWriteError, match="Reform the national total"):
        Simulation(situation=situation, tax_benefit_system=direct)
    applied = doubled()
    applied.apply_reform({CBO_AGI: {AGI_AT: 1.5 * total}})
    simulation = Simulation(
        situation=situation, tax_benefit_system=applied.tax_benefit_system
    )
    parameters = simulation.tax_benefit_system.parameters
    check_per_capita_series_is_current(parameters, CBO_AGI, AGI_AT)
    assert _value(AGI_SERIES, 2027, parameters) == pytest.approx(
        1.5 * total / _value(POPULATION_PATH, 2027), rel=1e-12
    )


def _remove_from_the_module_tree(path):
    """Take out of the module system's tree a series a failing test put
    there, so the failure does not carry into other tests."""
    if _find(system.parameters, path) is not None:
        remove_per_capita_series(system.parameters, path)
        system._parameters_at_instant_cache.clear()


def _dated(series):
    return [(entry.instant_str, entry.value) for entry in series.values_list]


def _restore_module_series(before):
    """Put back any module series a failing test wrote to."""
    for path, earlier in before.items():
        if _values_at(system.parameters, path) != _dated(earlier):
            restore_per_capita_series(system.parameters, path, earlier)
            system._parameters_at_instant_cache.clear()


class _ReturnsTheModuleTree(Reform):
    def apply(self):
        self.modify_parameters(lambda _: system.parameters)


@pytest.mark.parametrize("route", ["standalone", "reform"])
def test_a_modifier_that_returns_the_module_tree_is_refused(route):
    """Core installs whatever tree a modifier returns, and a modifier can
    return one other systems read, here the module system's own. That tree
    is refused as it is put in place, standalone or inside a reform, before
    any series is rebuilt or added on it: the module system's tree gains
    none of the series the simulation's tree held, and keeps its own."""

    class income_tax_reform_input(Variable):
        uprating = CPI_U

    class MovesInputToCpi(Reform):
        def apply(self):
            self.update_variable(income_tax_reform_input)

    expected = per_capita_path(INCOME_TAX_TOTAL)
    before = per_capita_series_state(system.parameters)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    try:
        parent = Simulation(
            situation={"people": {"you": {}}}, reform=DeclaresBothInputs
        )
        parent.apply_reform(MovesInputToCpi)
        policy = parent.tax_benefit_system
        assert _find(policy.parameters, expected) is not None
        with pytest.raises(
            ForeignParameterTreeError,
            match="returned a tree other than the one it was handed",
        ):
            if route == "standalone":
                policy.modify_parameters(lambda _: system.parameters)
            else:
                parent.apply_reform(_ReturnsTheModuleTree)
        assert _find(system.parameters, expected) is None
        assert system.parameters is module_tree
        assert _tree_snapshot(module_tree) == module_before
    finally:
        _remove_from_the_module_tree(expected)
        _restore_module_series(before)
    gc.collect()


@pytest.mark.parametrize("supplied", [False, True], ids=["default", "core_instance"])
def test_a_reform_that_puts_a_shared_tree_back_then_writes_a_series_is_refused(
    supplied,
):
    """A branch reform's modifier can return the tree the branch shares with
    its parent. That tree is refused as it is put in place, before the series
    the reform then writes or any rebuild reaches it, so the parent, the
    supplied system and the module system keep their trees, values and
    series. On a simulation built on a supplied core ``Reform`` instance,
    core's ``Reform.modify_parameters`` runs the modifier, and the tree it
    returns is refused the same way."""
    series = per_capita_path(SOI_SOCIAL_SECURITY)
    before = per_capita_series_state(system.parameters)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    kwargs = (
        {"tax_benefit_system": Reform.from_dict({}, country_id="us")(system)}
        if supplied
        else {}
    )
    kept = [
        (lender, lender.parameters, _tree_snapshot(lender.parameters))
        for lender in kwargs.values()
    ]
    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}}, **kwargs
    )
    root = simulation.tax_benefit_system.parameters
    expected = _values_at(root, series)
    root_before = _tree_snapshot(root)
    branch = simulation.get_branch("review")

    class PutsTheSharedTreeBackThenWrites(Reform):
        def apply(self):
            self.modify_parameters(lambda _: root)
            self.parameters.get_child(series).update(start=instant(AGI_AT), value=1.0)

    try:
        with pytest.raises(ForeignParameterTreeError):
            branch.apply_reform(PutsTheSharedTreeBackThenWrites)
        assert simulation.tax_benefit_system.parameters is root
        assert _values_at(root, series) == expected
        assert _tree_snapshot(root) == root_before
        assert _values_at(system.parameters, series) == _dated(before[series])
        assert system.parameters is module_tree
        assert _tree_snapshot(module_tree) == module_before
        for lender, tree, snapshot in kept:
            assert lender.parameters is tree
            assert _tree_snapshot(tree) == snapshot
    finally:
        _restore_module_series(before)
    gc.collect()


class _ModifiesParameters(Reform):
    def apply(self):
        self.modify_parameters(lambda parameters: parameters)


def test_a_traced_tuple_whose_later_member_fails_keeps_its_tracing_root():
    """In a tuple, an earlier member can put a new tree in place (core's
    ``Reform.modify_parameters`` installs a copy of its baseline's tree,
    which is not traced) and a later one fail before reading parameters.
    The failed member put no tree in place itself, so the tuple primes the
    tree it ended on: the simulation's later calculations are traced."""
    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}},
        tax_benefit_system=Reform.from_dict({}, country_id="us")(system),
        trace=True,
    )
    with pytest.raises(RuntimeError, match="before reading"):
        simulation.apply_reform((_ModifiesParameters, _FailsBeforeReadingParameters))
    root = simulation.tax_benefit_system.__dict__["shared_parameters"]
    assert getattr(root, "tracer", None) is simulation.tracer
    assert root.trace


def test_a_modifier_that_returns_another_simulations_tree_is_refused():
    """A tree a modifier returns is refused unless it is the one core handed
    it, whether or not it is marked shared: here a branch made with its own
    system returns its parent's tree, which the parent holds alone (its
    reform gave it a private copy). The refusal comes before the deduction
    the branch's reform would then set or any series rebuild, so the parent
    keeps its tree, values and series, and the module system its own."""
    situation = {"people": {"you": {"age": {2026: 40}}}}
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    parent = Simulation(situation=situation)
    parent.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    root = parent.tax_benefit_system.parameters
    assert not tree_is_shared(root)
    deduction = get_parameter(root, STANDARD_DEDUCTION)("2026-01-01")
    root_before = _tree_snapshot(root)
    branch = parent.get_branch("scenario", clone_system=True)

    class ReturnsTheParentTreeThenSetsTheDeduction(Reform):
        def apply(self):
            self.modify_parameters(lambda _: root)
            self.parameters.get_child(STANDARD_DEDUCTION).update(
                start=instant("2026-01-01"), value=1.0
            )

    with pytest.raises(ForeignParameterTreeError):
        branch.apply_reform(ReturnsTheParentTreeThenSetsTheDeduction)
    assert parent.tax_benefit_system.parameters is root
    assert get_parameter(root, STANDARD_DEDUCTION)("2026-01-01") == deduction
    assert _tree_snapshot(root) == root_before
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    gc.collect()


def test_a_construction_reform_that_returns_an_unmarked_tree_is_refused():
    """While a system is built with a reform, its tree is its own, and a
    tree the reform's modifier returns may be read elsewhere though nothing
    marked it. It is refused before the reform's later write, any
    backdating or any series rebuild reaches it, so no simulation is built,
    and that tree and the module system's keep their values and series."""
    foreign = unmark_tree_shared(system.parameters.clone())
    foreign_before = _tree_snapshot(foreign)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)

    class ReturnsAnotherTreeThenSetsTheDeduction(Reform):
        def apply(self):
            self.modify_parameters(lambda _: foreign)
            self.parameters.get_child(STANDARD_DEDUCTION).update(
                start=instant("2026-01-01"), value=1.0
            )

    with pytest.raises(ForeignParameterTreeError):
        Simulation(
            situation={"people": {"you": {"age": {2026: 40}}}},
            reform=ReturnsAnotherTreeThenSetsTheDeduction,
        )
    assert _tree_snapshot(foreign) == foreign_before
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    gc.collect()


class _HalvesTheDeduction(Reform):
    def apply(self):
        def modify(parameters):
            parameters.get_child(STANDARD_DEDUCTION).update(
                start=instant("2026-01-01"), value=2_000.0
            )
            return parameters

        self.modify_parameters(modify)


def test_core_reform_copy_of_a_baseline_tree_is_kept():
    """A reform applied to a simulation built on a supplied core ``Reform``
    instance reaches core's ``Reform.modify_parameters``, which hands the
    modifier a deep copy of the instance's baseline tree. That copy carries
    the baseline's shared mark but has one reader, so a modifier that
    returns it is not refused: the copy is kept as it was handed, unmarked."""
    handed = []

    class HalvesTheDeductionOnTheHandedTree(Reform):
        def apply(self):
            def modify(parameters):
                handed.append(parameters)
                parameters.get_child(STANDARD_DEDUCTION).update(
                    start=instant("2026-01-01"), value=2_000.0
                )
                return parameters

            self.modify_parameters(modify)

    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}},
        tax_benefit_system=Reform.from_dict({}, country_id="us")(system),
    )
    simulation.apply_reform(HalvesTheDeductionOnTheHandedTree)
    tree = simulation.tax_benefit_system.__dict__["shared_parameters"]
    assert handed and tree is handed[-1]
    assert not tree_is_shared(tree)
    assert tree is not system.parameters
    assert get_parameter(tree, STANDARD_DEDUCTION)("2026-01-01") == 2_000.0
    assert get_parameter(system.parameters, STANDARD_DEDUCTION)("2026-01-01") != 2_000.0
    gc.collect()


def _derived_paths(tree):
    return sorted(derived_per_capita_series(tree))


def _series_snapshot(tree):
    """Each derived series in ``tree``: its mark and its dated values."""
    return {
        path: (_find(tree, path).metadata.get(DERIVED_FROM), _values_at(tree, path))
        for path in _derived_paths(tree)
    }


def _tree_snapshot(tree):
    """What a refused reform must leave alone in a tree it did not assign."""
    return (
        _series_snapshot(tree),
        _values_at(tree, STANDARD_DEDUCTION),
        _values_at(tree, CBO_AGI),
    )


_ASSIGNING_ROUTES = [
    "apply_reform",
    "branch",
    "construction",
    "supplied_instance",
    "apply_reform_set",
    "own_apply_reform_set",
    "extension",
]


@pytest.mark.parametrize("route", _ASSIGNING_ROUTES)
def test_a_reform_that_assigns_another_systems_tree_is_refused(route):
    """A reform whose ``apply`` assigns ``parameters`` itself can put in place
    a tree another system reads, such as another simulation's own tree,
    which is not marked shared (the next test covers a marked one). Its own
    writes reach that tree, as on main, and then it is refused, on every
    route that applies a reform, before any series is rebuilt or added on
    that tree: its derived series keep their state from before the reform,
    so the stale AGI series stays stale and the missing Social Security
    series stays missing, and only the deduction the reform set differs. The
    parent (which holds its own tree), the lending system and the
    module-level ``system`` keep their trees and values. The routes:
    ``Simulation.apply_reform`` on a simulation and on a branch; ``reform=``
    at construction; core's application of ``reform=`` to a supplied core
    ``Reform`` instance; ``apply_reform_set`` called on such an instance's
    simulation system, and on a policyengine-us simulation's system after
    construction; and the copy that ages the instance's dataset."""
    foreign = unmark_tree_shared(system.parameters.clone())
    _find(foreign, CBO_AGI).update(
        start=instant(AGI_AT), value=2 * _value(CBO_AGI, 2027)
    )
    dropped = per_capita_path(SOI_SOCIAL_SECURITY)
    parent_path, _, name = dropped.rpartition(".")
    del _find(foreign, parent_path).children[name]
    series_before = _series_snapshot(foreign)
    assert per_capita_path(CBO_AGI) in stale_per_capita_series(foreign)
    module_before = _tree_snapshot(system.parameters)
    module_tree = system.parameters

    class AssignsAnotherTreeThenSetsTheDeduction(Reform):
        def apply(self):
            self.parameters = foreign
            self.parameters.get_child(STANDARD_DEDUCTION).update(
                start=instant("2026-01-01"), value=1.0
            )

    reform = AssignsAnotherTreeThenSetsTheDeduction
    situation = {"people": {"you": {"age": {2026: 40}}}}
    kept = []
    if route in ("supplied_instance", "apply_reform_set", "extension"):
        lender = Reform.from_dict({}, country_id="us")(system)
        kept.append((lender, lender.parameters, _tree_snapshot(lender.parameters)))
    if route == "apply_reform":
        simulation = Simulation(situation=situation)
        with pytest.raises(ForeignParameterTreeError):
            simulation.apply_reform(reform)
    elif route == "branch":
        parent = Simulation(situation=situation)
        # Give the parent a tree of its own, so it is checked apart from the
        # module-level system's.
        parent.apply_reform({STANDARD_DEDUCTION: {"2026-01-01": 3_000.0}})
        parent_policy = parent.tax_benefit_system
        assert parent_policy.parameters is not module_tree
        kept.append(
            (
                parent_policy,
                parent_policy.parameters,
                _tree_snapshot(parent_policy.parameters),
            )
        )
        branch = parent.get_branch("assigns")
        with pytest.raises(ForeignParameterTreeError):
            branch.apply_reform(reform)
    elif route == "construction":
        with pytest.raises(ForeignParameterTreeError):
            Simulation(situation=situation, reform=reform)
    elif route == "supplied_instance":
        with pytest.raises(ForeignParameterTreeError):
            Simulation(situation=situation, tax_benefit_system=lender, reform=reform)
    elif route == "apply_reform_set":
        simulation = Simulation(situation=situation, tax_benefit_system=lender)
        with pytest.raises(ForeignParameterTreeError):
            simulation.tax_benefit_system.apply_reform_set(reform)
    elif route == "own_apply_reform_set":
        simulation = Simulation(situation=situation)
        assert getattr(type(simulation.tax_benefit_system), "owns_installed_tree")
        with pytest.raises(ForeignParameterTreeError):
            simulation.tax_benefit_system.apply_reform_set(reform)
    else:
        with pytest.raises(ForeignParameterTreeError):
            dataset_extension_system(
                share_spm_policy(lender), reform, True, "2024-01-01"
            )
    # The reform's own write reached the tree it assigned, as on main, and
    # nothing else did.
    assert get_parameter(foreign, STANDARD_DEDUCTION)("2026-01-01") == 1.0
    assert _series_snapshot(foreign) == series_before
    assert _find(foreign, dropped) is None
    assert system.parameters is module_tree
    assert _tree_snapshot(system.parameters) == module_before
    for holder, tree, snapshot in kept:
        held = holder.__dict__.get(
            "shared_parameters", holder.__dict__.get("parameters")
        )
        assert held is tree
        assert _tree_snapshot(tree) == snapshot
    gc.collect()


@pytest.mark.parametrize("route", ["apply_reform", "construction"])
def test_a_reform_that_assigns_a_marked_tree_and_reads_it_gets_a_copy_or_is_refused(
    route,
):
    """A tree marked shared that a reform assigns and then reads through
    ``self.parameters`` is copied by that read where the copy-on-write
    barrier is armed (``Simulation.apply_reform``) and has taken no copy yet
    in that application, as any shared tree is: the simulation holds its own
    copy with the reform's write and calculates with it, and the assigned
    tree keeps its values. The reform here assigns before its first read.
    The barrier takes one copy per application, so a reform that first read
    the shared tree the simulation borrows would then read and write the
    assigned tree itself, and be refused. Construction arms no barrier, so
    there the write reaches the assigned tree, as on main, and the tree is
    refused before any series is rebuilt on it."""
    marked = mark_tree_shared(system.parameters.clone())
    before = _tree_snapshot(marked)

    class AssignsAMarkedTreeThenSetsTheDeduction(Reform):
        def apply(self):
            self.parameters = marked
            self.parameters.get_child(STANDARD_DEDUCTION).update(
                start=instant("2026-01-01"), value=1.0
            )

    reform = AssignsAMarkedTreeThenSetsTheDeduction
    situation = {"people": {"you": {"age": {2026: 40}}}}
    if route == "apply_reform":
        simulation = Simulation(situation=situation)
        simulation.apply_reform(reform)
        parameters = simulation.tax_benefit_system.parameters
        assert parameters is not marked
        assert _value(STANDARD_DEDUCTION, 2026, parameters) == 1.0
        assert _tree_snapshot(marked) == before
    else:
        with pytest.raises(ForeignParameterTreeError):
            Simulation(situation=situation, reform=reform)
        assert get_parameter(marked, STANDARD_DEDUCTION)("2026-01-01") == 1.0
        assert _series_snapshot(marked) == before[0]
        assert _values_at(marked, CBO_AGI) == before[2]
    gc.collect()


_ORDINARY_REFORMS = {
    "modify_parameters": _HalvesTheDeduction,
    "dictionary": {STANDARD_DEDUCTION: {"2026-01-01": 2_000.0}},
    "total": {CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}},
    "tuple": (
        _HalvesTheDeduction,
        {CBO_AGI: {AGI_AT: 2 * _value(CBO_AGI, 2027)}},
    ),
}


@pytest.mark.parametrize("route", ["construction", "supplied_instance", "extension"])
@pytest.mark.parametrize("kind", sorted(_ORDINARY_REFORMS))
def test_an_ordinary_reform_passes_every_application(route, kind):
    """A reform that changes values in place or through ``modify_parameters``
    is not refused on any route that applies it more than once: construction
    applies ``reform=`` twice and core once more, and a supplied core
    ``Reform`` instance's dataset copy applies it before core does. The
    deduction or the AGI total it sets is what the system calculates with,
    and a reformed total's per-capita series follows it."""
    reform = _ORDINARY_REFORMS[kind]
    situation = {"people": {"you": {"age": {2026: 40}}}}
    if route == "construction":
        policy = Simulation(situation=situation, reform=reform).tax_benefit_system
    elif route == "supplied_instance":
        policy = Simulation(
            situation=situation,
            tax_benefit_system=Reform.from_dict({}, country_id="us")(system),
            reform=reform,
        ).tax_benefit_system
    else:
        policy = dataset_extension_system(
            share_spm_policy(Reform.from_dict({}, country_id="us")(system)),
            reform,
            True,
            "2024-01-01",
        )
    parameters = policy.parameters
    if kind != "total":
        assert _value(STANDARD_DEDUCTION, 2026, parameters) == 2_000.0
    if kind in ("total", "tuple"):
        assert _value(CBO_AGI, 2027, parameters) == 2 * _value(CBO_AGI, 2027)
        assert _value(per_capita_path(CBO_AGI), 2027, parameters) == pytest.approx(
            2 * _value(CBO_AGI, 2027) / _value(POPULATION_PATH, 2027, parameters),
            rel=1e-12,
        )
    assert stale_per_capita_series(parameters) == []
    gc.collect()


def test_a_parameter_reform_on_a_shared_tree_keeps_its_copy():
    """The copy-on-write clone a reform takes of a shared tree is the
    system's own, so a modifier that returns it is not refused, and the
    series rebuild after the reform runs on it: the modifier doubles the AGI
    total, and the clone's AGI per-capita series follows it, while the
    shared tree keeps its total. A later reform applies to the clone too."""
    simulation = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    root = simulation.tax_benefit_system.parameters
    total = _value(CBO_AGI, 2027)

    class HalvesTheDeductionAndDoublesTheAgiTotal(Reform):
        def apply(self):
            def modify(parameters):
                parameters.get_child(STANDARD_DEDUCTION).update(
                    start=instant("2026-01-01"), value=2_000.0
                )
                parameters.get_child(CBO_AGI).update(
                    start=instant(AGI_AT), value=2 * total
                )
                return parameters

            self.modify_parameters(modify)

    simulation.apply_reform(HalvesTheDeductionAndDoublesTheAgiTotal)
    copied = simulation.tax_benefit_system.parameters
    assert copied is not root
    assert _value(per_capita_path(CBO_AGI), 2027, copied) == pytest.approx(
        2 * total / _value(POPULATION_PATH, 2027, copied), rel=1e-12
    )
    assert stale_per_capita_series(copied) == []
    assert _value(CBO_AGI, 2027, root) == total
    simulation.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})
    tree = simulation.tax_benefit_system.parameters
    assert tree is copied
    assert _value("gov.ssa.uprating", 2027, tree) == 500.0
    assert stale_per_capita_series(tree) == []
    assert get_parameter(tree, STANDARD_DEDUCTION)("2026-01-01") == 2_000.0
    assert _value(CBO_AGI, 2027, tree) == 2 * total
    gc.collect()


def test_a_collected_record_vouches_for_no_new_tree():
    """The record of a system's own tree holds that tree weakly. Once the
    tree is collected, the record matches no tree, so a new object Python
    puts at the collected tree's address is not the system's own, and a tree
    put in place there is refused."""
    from policyengine_core.parameters import ParameterNode

    spm = importlib.import_module("policyengine_us.spm")
    before = _toy_tree()
    policy = _ToyPolicy(before)
    reused = None
    # CPython hands a freed block to the next object of its size, so a bare
    # node allocated right after the collection usually takes the old
    # address. Repeat until one does.
    for _ in range(50):
        recorded = ParameterNode("", data={})
        record_own_tree(policy, recorded)
        assert holds_own_tree(policy, recorded)
        address = id(recorded)
        del recorded
        gc.collect()
        assert spm._OWN_TREES[policy]() is None
        made = []
        for _ in range(1_000):
            made.append(ParameterNode.__new__(ParameterNode))
            if id(made[-1]) == address:
                reused = made[-1]
                break
        for node in made:
            assert not holds_own_tree(policy, node)
        if reused is not None:
            break
    assert reused is not None, "no new node took a collected tree's address"
    ParameterNode.__init__(reused, "", data={"calibration": {"gov": {}}})
    policy.parameters = reused
    assert not holds_own_tree(policy, reused)
    with pytest.raises(ForeignParameterTreeError):
        refuse_unowned_tree(policy, before)
    with pytest.raises(ForeignParameterTreeError):
        own_installed_tree(policy, before)
    assert policy.parameters is reused
    assert not holds_own_tree(policy, reused)


ADDED = "gov.irs.probe_added"


def _adds_a_parameter_from_2025(tree):
    from policyengine_core.parameters import Parameter

    node = tree.get_child("gov.irs")
    if "probe_added" not in node.children:
        node.add_child(
            "probe_added", Parameter(ADDED, data={"values": {"2025-01-01": 7.0}})
        )
    return tree


@pytest.mark.parametrize("returned", ["captured", "captured_stale_agi", "handed"])
def test_a_modifier_that_returns_a_captured_tree_is_refused_before_backdating(
    returned,
):
    """Building a system applies ``reform=`` twice and backdates, in between,
    the parameters the first application added. A modifier that ignores the
    tree it is handed and returns the same captured tree each time, after
    adding a parameter dated 2025 to it, is refused on the first
    application, before the system backdates that tree or rebuilds a series
    on it: the captured tree keeps its series (a stale AGI series stays
    stale, refused for the tree rather than as a series write), and the
    parameter it added has no value before 2025. A modifier that adds the
    parameter to the tree it is handed passes, and the system backdates
    the parameter."""
    situation = {"people": {"you": {"age": {2026: 40}}}}
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    if returned == "handed":

        class AddsToTheHandedTree(Reform):
            def apply(self):
                self.modify_parameters(_adds_a_parameter_from_2025)

        simulation = Simulation(situation=situation, reform=AddsToTheHandedTree)
        tree = simulation.tax_benefit_system.parameters
        assert get_parameter(tree, ADDED)("2016-01-01") == 7.0
        assert "probe_added" not in system.parameters.gov.irs.children
    else:
        captured = unmark_tree_shared(system.parameters.clone())
        if returned == "captured_stale_agi":
            _find(captured, CBO_AGI).update(
                start=instant(AGI_AT), value=2 * _value(CBO_AGI, 2027)
            )
            assert per_capita_path(CBO_AGI) in stale_per_capita_series(captured)
        series_before = _series_snapshot(captured)

        class ReturnsTheCapturedTree(Reform):
            def apply(self):
                self.modify_parameters(lambda _: _adds_a_parameter_from_2025(captured))

        with pytest.raises(ForeignParameterTreeError):
            Simulation(situation=situation, reform=ReturnsTheCapturedTree)
        assert _series_snapshot(captured) == series_before
        assert get_parameter(captured, ADDED)("2025-01-01") == 7.0
        assert get_parameter(captured, ADDED)("2016-01-01") is None
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    gc.collect()


@pytest.mark.parametrize(
    "route", ["apply_reform", "own_apply_reform_set", "apply_reform_set"]
)
def test_a_reform_that_assigns_a_tree_and_then_fails_is_refused_for_it(route):
    """A reform that assigns another system's tree and then fails for its
    own reason is refused for that tree too: it raises
    ``ForeignParameterTreeError`` with its own error as the cause, so the
    caller learns to discard the system rather than apply another reform,
    which would rebuild series on that tree. No series is rebuilt or added
    on the tree (its stale AGI series stays stale), and the lending system
    and the module system keep their trees. The routes:
    ``Simulation.apply_reform``; ``apply_reform_set`` on a policyengine-us
    simulation's system; and ``apply_reform_set`` on the system of a
    simulation built on a supplied core ``Reform`` instance, whose
    ``apply_reform_set`` is core's."""
    foreign = unmark_tree_shared(system.parameters.clone())
    _find(foreign, CBO_AGI).update(
        start=instant(AGI_AT), value=2 * _value(CBO_AGI, 2027)
    )
    foreign_before = _tree_snapshot(foreign)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)

    class AssignsAnotherTreeThenFails(Reform):
        def apply(self):
            self.parameters = foreign
            raise RuntimeError("the reform's own failure")

    situation = {"people": {"you": {"age": {2026: 40}}}}
    kept = []
    if route == "apply_reform_set":
        lender = Reform.from_dict({}, country_id="us")(system)
        kept.append((lender, lender.parameters, _tree_snapshot(lender.parameters)))
        simulation = Simulation(situation=situation, tax_benefit_system=lender)
        assert not getattr(
            type(simulation.tax_benefit_system), "owns_installed_tree", False
        )
        apply = simulation.tax_benefit_system.apply_reform_set
    elif route == "own_apply_reform_set":
        simulation = Simulation(situation=situation)
        assert getattr(type(simulation.tax_benefit_system), "owns_installed_tree")
        apply = simulation.tax_benefit_system.apply_reform_set
    else:
        simulation = Simulation(situation=situation)
        apply = simulation.apply_reform
    with pytest.raises(ForeignParameterTreeError) as refused:
        apply(AssignsAnotherTreeThenFails)
    assert isinstance(refused.value.__cause__, RuntimeError)
    assert str(refused.value.__cause__) == "the reform's own failure"
    assert _tree_snapshot(foreign) == foreign_before
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    for holder, tree, snapshot in kept:
        held = holder.__dict__.get(
            "shared_parameters", holder.__dict__.get("parameters")
        )
        assert held is tree
        assert _tree_snapshot(tree) == snapshot
    gc.collect()


def test_a_modifier_that_assigns_a_tree_and_then_fails_is_refused_for_it():
    """A direct ``modify_parameters`` on the system of a simulation built on
    a supplied core ``Reform`` instance runs core's ``modify_parameters``,
    which installs no tree when the modifier raises. The modifier can still
    assign the system's tree through a closure and then fail for its own
    reason. That tree is refused too, with the modifier's error as the
    cause, before any series is rebuilt on it. So a caller that catches only
    the modifier's own error does not go on to apply another reform, which
    would take the assigned tree as the system's own and rebuild its series:
    the assigned tree's stale AGI series stays stale, and the lending
    instance and the module system keep their trees."""
    foreign = unmark_tree_shared(system.parameters.clone())
    _find(foreign, CBO_AGI).update(
        start=instant(AGI_AT), value=2 * _value(CBO_AGI, 2027)
    )
    foreign_before = _tree_snapshot(foreign)
    module_tree = system.parameters
    module_before = _tree_snapshot(module_tree)
    lender = Reform.from_dict({}, country_id="us")(system)
    lender_tree = lender.parameters
    lender_before = _tree_snapshot(lender_tree)
    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}},
        tax_benefit_system=lender,
    )
    policy = simulation.tax_benefit_system
    assert not getattr(type(policy), "owns_installed_tree", False)

    def assigns_then_fails(_):
        policy.parameters = foreign
        raise RuntimeError("the modifier's own failure")

    def modify_then_apply_another_reform():
        try:
            policy.modify_parameters(assigns_then_fails)
        except RuntimeError:
            pass
        simulation.apply_reform({"gov.ssa.uprating": {"2027-01-01": 500.0}})

    with pytest.raises(ForeignParameterTreeError) as refused:
        modify_then_apply_another_reform()
    assert isinstance(refused.value.__cause__, RuntimeError)
    assert str(refused.value.__cause__) == "the modifier's own failure"
    assert policy.__dict__["shared_parameters"] is foreign
    assert per_capita_path(CBO_AGI) in stale_per_capita_series(foreign)
    assert _tree_snapshot(foreign) == foreign_before
    assert lender.parameters is lender_tree
    assert _tree_snapshot(lender_tree) == lender_before
    assert system.parameters is module_tree
    assert _tree_snapshot(module_tree) == module_before
    gc.collect()


def test_a_core_instance_modifier_that_assigns_a_tree_and_then_fails_is_refused():
    """The same failure path on a toy core ``Reform`` instance, with no
    full-tree copy: a modifier that fails without putting a tree in place
    raises its own error, and one that assigns the system's tree through a
    closure and then fails is refused for that tree, with its own error as
    the cause."""
    policy = with_parameter_barrier(_ToyCoreInstance())
    tree = policy.__dict__["shared_parameters"]
    expected = _toy_history(tree)

    def fails(_):
        raise RuntimeError("the modifier's own failure")

    with pytest.raises(RuntimeError, match="own failure"):
        policy.modify_parameters(fails)
    assert policy.__dict__["shared_parameters"] is tree

    foreign = _toy_tree()

    def assigns_then_fails(_):
        policy.parameters = foreign
        raise RuntimeError("the modifier's own failure")

    with pytest.raises(ForeignParameterTreeError) as refused:
        policy.modify_parameters(assigns_then_fails)
    assert isinstance(refused.value.__cause__, RuntimeError)
    assert str(refused.value.__cause__) == "the modifier's own failure"
    assert policy.__dict__["shared_parameters"] is foreign
    assert _toy_history(tree) == expected


def test_a_refused_borrower_leaves_its_lenders_parameter_views():
    """An ordinary simulation borrows the module system's tree and its cache
    of parameter views. A reform that assigns another tree without reading
    the borrowed one is refused, and the simulation ends with an empty cache
    of its own (assigning the tree gives it one, and the steps after the
    failure another) rather than empty the module system's, whose views are
    of a tree the reform never reached."""
    foreign = _toy_tree()
    simulation = Simulation(situation={"people": {"you": {"age": {2026: 40}}}})
    policy = simulation.tax_benefit_system
    views = system._parameters_at_instant_cache
    assert policy._parameters_at_instant_cache is views
    # The view is the test's own: core may leave this cache empty on a read.
    at = instant("1900-01-01")
    views[at] = object()
    before = dict(views)

    class AssignsAnotherTree(Reform):
        def apply(self):
            self.parameters = foreign

    try:
        with pytest.raises(ForeignParameterTreeError):
            simulation.apply_reform(AssignsAnotherTree)
        assert policy.__dict__["shared_parameters"] is foreign
        assert policy._parameters_at_instant_cache is not views
        assert system._parameters_at_instant_cache is views
        assert views == before
    finally:
        del views[at]
    gc.collect()


def test_a_borrower_caches_views_of_a_tree_it_assigns_in_its_own_cache():
    """A policy that borrows a shared tree also borrows its lender's cache
    of parameter views. A reform that assigns an unmarked tree and then reads
    a view through core's ``get_parameters_at_instant`` takes no copy, so
    the view must go to a cache of the policy's own: one left in the
    lender's would give the lender's later reads the assigned tree's values,
    and a lender such as the module system cannot be discarded. The lender's
    own views stay too."""
    earlier, at = instant("2024-01-01"), instant("2025-01-01")
    lenders_view = object()
    policy = with_parameter_barrier(_ToyPolicy(mark_tree_shared(_toy_tree())))
    lenders_views = policy._parameters_at_instant_cache
    lenders_views[earlier] = lenders_view
    foreign = _toy_tree()

    def assigns_reads_then_fails():
        policy.parameters = foreign
        TaxBenefitSystem.get_parameters_at_instant(policy, at)
        raise RuntimeError("fails after reading the assigned tree")

    with policy.detaching_parameters():
        with pytest.raises(RuntimeError, match="after reading"):
            apply_refusing_series_writes(policy, None, assigns_reads_then_fails)
    assert policy.__dict__["shared_parameters"] is foreign
    assert lenders_views == {earlier: lenders_view}
    assert policy._parameters_at_instant_cache is not lenders_views


@pytest.mark.parametrize("members", ["one", "tuple"])
@pytest.mark.parametrize("how", ["assigns", "assigns_then_fails", "returns"])
def test_a_traced_simulation_does_not_prime_a_tree_a_refused_reform_left(how, members):
    """After a failed reform, a traced simulation primes a new tree with its
    tracer, which priming writes onto the tree's root. A tree the reform put
    in place that may be another system's (one it assigned, whether or not
    it then failed, or one its modifier returned) is refused and not
    primed: its root gets no trace flag or tracer. A tuple whose later
    member leaves that tree is refused as that member is, and the tuple's
    own failure steps do not prime the tree either."""
    foreign = unmark_tree_shared(system.parameters.clone())
    assert not getattr(foreign, "trace", False)
    assert getattr(foreign, "tracer", None) is None

    class PutsAnotherTreeInPlace(Reform):
        def apply(self):
            if how == "returns":
                self.modify_parameters(lambda _: foreign)
                return
            self.parameters = foreign
            if how == "assigns_then_fails":
                raise RuntimeError("the reform's own failure")

    reform = PutsAnotherTreeInPlace
    if members == "tuple":
        reform = (DeclaresNothing, PutsAnotherTreeInPlace)
    simulation = Simulation(
        situation={"people": {"you": {"age": {2026: 40}}}}, trace=True
    )
    with pytest.raises(ForeignParameterTreeError):
        simulation.apply_reform(reform)
    assert not getattr(foreign, "trace", False)
    assert getattr(foreign, "tracer", None) is None
    gc.collect()


def test_the_refusals_survive_pickle_and_copy():
    """Both refusals rebuild from what they hold now, not through their
    constructors, so pickle (a process pool hands errors back this way) and
    ``copy`` give the same error: its current ``args`` and message, its
    notes, and the series a ``DerivedSeriesWriteError`` holds now, also
    after ``args`` was reassigned or ``written`` cleared."""
    series = {per_capita_path(CBO_AGI): CBO_AGI}
    noted = ForeignParameterTreeError()
    noted.add_note("a note on the refusal")
    renamed = ForeignParameterTreeError()
    renamed.args = ("a message the caller set",)
    written = DerivedSeriesWriteError(series)
    written.add_note("a note the caller added")
    cleared = DerivedSeriesWriteError(series)
    cleared.written.clear()
    reworded = DerivedSeriesWriteError(series)
    reworded.args = ("a message the caller set",)
    assert str(renamed) == str(reworded) == "a message the caller set"
    assert cleared.written == {}
    assert per_capita_path(CBO_AGI) in str(cleared)
    for error, notes in (
        (noted, ["a note on the refusal"]),
        (renamed, None),
        (written, ["a note the caller added"]),
        (cleared, None),
        (reworded, None),
    ):
        for copied in (
            *(
                pickle.loads(pickle.dumps(error, protocol))
                for protocol in range(pickle.HIGHEST_PROTOCOL + 1)
            ),
            copy.copy(error),
            copy.deepcopy(error),
        ):
            assert type(copied) is type(error)
            assert copied.args == error.args
            assert str(copied) == str(error)
            assert getattr(copied, "__notes__", None) == notes
            if isinstance(error, DerivedSeriesWriteError):
                assert copied.written == error.written


class _HashFailsAfterAssignment(_ToyCoreInstance):
    """A core ``Reform`` instance whose own ``__hash__`` fails once a reform
    has assigned its tree."""

    assigned = False

    def __hash__(self):
        if self.assigned:
            raise RuntimeError("the system's own hash failed")
        return id(self)


class _SimulationOnACorePolicy(
    SPMSimulationMixin, PerCapitaReformMixin, CoreSimulation
):
    """Exercise reform dispatch and tracing without building populations."""

    def __init__(self, policy, *, trace=False):
        self.tax_benefit_system = policy
        self.branch_name = "default"
        self.branches = {}
        self.steps = []
        self._claim_tax_benefit_systems()
        self.trace = trace

    def _bind_to_tax_benefit_system(self):
        self.steps.append("bind")

    def _invalidate_all_caches(self):
        self.steps.append("invalidate")


@pytest.mark.parametrize(
    "route",
    [
        "core_apply_reform_set",
        "core_modify_parameters",
        "simulation_apply_reform",
        "simulation_apply_reform_built",
        "simulation_apply_reform_tuple",
    ],
)
def test_incoming_refusal_is_preserved(route):
    """Keep the refusal, cause and context when ownership lookup would fail."""
    policy = with_parameter_barrier(_HashFailsAfterAssignment())
    foreign = mark_tree_shared(_toy_tree())
    cause = RuntimeError("the reform's own failure")
    refusal = ForeignParameterTreeError()

    class AssignsThenRaisesARefusal(Reform):
        def apply(self):
            self.parameters = foreign
            self.assigned = True
            try:
                raise cause
            except RuntimeError as error:
                raise refusal from error

    if route.startswith("simulation_"):
        policy._per_capita_uprating_built = route == "simulation_apply_reform_built"
        use_tuple = route == "simulation_apply_reform_tuple"
        simulation = _SimulationOnACorePolicy(policy, trace=use_tuple)
        reform = (
            (AssignsThenRaisesARefusal,) if use_tuple else AssignsThenRaisesARefusal
        )

    with pytest.raises(ForeignParameterTreeError) as refused:
        if route == "core_apply_reform_set":
            policy.apply_reform_set(AssignsThenRaisesARefusal)
        elif route == "core_modify_parameters":
            policy.modify_parameters(lambda _: AssignsThenRaisesARefusal.apply(policy))
        else:
            simulation.apply_reform(reform)
    assert refused.value is refusal
    assert refusal.__cause__ is cause
    assert refusal.__context__ is cause
    assert policy.__dict__["shared_parameters"] is foreign
    with pytest.raises(RuntimeError, match="own hash"):
        hash(policy)


@pytest.mark.parametrize(
    "trace, nested",
    [(False, False), (True, False), (True, True)],
    ids=["untraced", "traced", "traced_nested"],
)
def test_failed_reform_on_core_policy_refuses_marked_foreign_root(trace, nested):
    """Check ownership before tracing can detach a marked foreign root."""
    policy = with_parameter_barrier(_ToyCoreInstance())
    mark_tree_shared(policy.parameters)
    assert not getattr(policy, "_per_capita_uprating_built", False)
    simulation = _SimulationOnACorePolicy(policy, trace=trace)
    tree = policy.parameters
    expected = _toy_history(tree)

    class FailsBeforeAssigning(Reform):
        def apply(self):
            raise RuntimeError("the reform's own failure")

    with pytest.raises(RuntimeError, match="own failure"):
        simulation.apply_reform(FailsBeforeAssigning)
    assert simulation.steps == ["bind", "invalidate", "bind"]
    assert policy.__dict__["shared_parameters"] is tree

    foreign = mark_tree_shared(_toy_tree())
    failure = RuntimeError("the reform's own failure")

    class AssignsThenFails(Reform):
        def apply(self):
            self.parameters = foreign
            raise failure

    class AppliesFailingReform(Reform):
        def apply(self):
            simulation.apply_reform(AssignsThenFails)

    with pytest.raises(ForeignParameterTreeError) as refused:
        simulation.apply_reform(AppliesFailingReform if nested else AssignsThenFails)
    assert refused.value.__cause__ is failure
    assert refused.value.__context__ is failure
    assert simulation.steps == ["bind", "invalidate", "bind"] * (3 if nested else 2)
    assert policy.__dict__["shared_parameters"] is foreign
    assert not getattr(foreign, "trace", False)
    assert getattr(foreign, "tracer", None) is None
    assert _toy_history(tree) == expected
