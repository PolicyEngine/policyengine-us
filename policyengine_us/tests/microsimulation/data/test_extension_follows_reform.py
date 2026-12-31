"""A single-year dataset ages on the system its simulation runs on.

``Microsimulation`` extends an entity-level single-year dataset to every year
it stores before core applies anything else. These tests check that the
stored years follow the simulation's own uprating series: unchanged with no
reform, and moved by exactly the reformed growth under a reform to an
uprating parameter, whichever way the reform arrives (issue #10789).

The dataset is three synthetic people, not survey data.
"""

import gc

import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import Parameter
from policyengine_core.periods import instant, period
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.data.economic_assumptions import extend_single_year_dataset
from policyengine_us.system import system
from policyengine_us.tools.calculate_chunked import calculate_chunked
from policyengine_us.tools.per_capita_uprating import (
    PER_CAPITA_FUNCTION,
    per_capita_path,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

BASE_YEAR = 2024
LAST_YEAR = 2036
SOI_SS = "calibration.gov.irs.soi.social_security"
CBO_AGI = "calibration.gov.cbo.income_by_source.adjusted_gross_income"
SSA_UPRATING = "gov.ssa.uprating"
# A series that only inputs follow. Core refuses a zero in an index on a date
# that an amount in the law grows on from.
OUT_OF_POCKET = "calibration.gov.hhs.cms.moop_per_capita"
OUT_OF_POCKET_ZERO_2026 = {OUT_OF_POCKET: {"2026-01-01.2026-12-31": 0}}
POPULATION = "calibration.gov.census.populations.total"
WEIGHTS = ("household_weight", "tax_unit_weight", "spm_unit_weight")
# Columns that age on a national total, through its per-capita series.
PER_CAPITA_COLUMNS = (
    "social_security_retirement",
    "taxable_interest_income",
    "employment_income",
    "ssi_reported",
)


def _series_per_person(parameters):
    """Each series of a national total per person, by path."""
    return {
        node.name: node
        for node in parameters.get_descendants()
        if isinstance(node, Parameter)
        and (node.metadata.get("calculated") or {}).get("function")
        == PER_CAPITA_FUNCTION
    }


# Recorded before any test builds a reformed simulation.
DEFAULT_SERIES = _series_per_person(system.parameters)


def _dataset():
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_household_id": [1, 1, 2],
                "person_tax_unit_id": [1, 1, 2],
                "person_spm_unit_id": [1, 1, 2],
                "person_family_id": [1, 1, 2],
                "person_marital_unit_id": [1, 2, 3],
                "person_weight": [10.0, 10.0, 20.0],
                "age": [70, 68, 40],
                "social_security_retirement": [20_000.0, 9_000.0, 0.0],
                "veterans_benefits": [10_000.0, 0.0, 0.0],
                "taxable_interest_income": [1_000.0, 0.0, 50.0],
                "employment_income": [0.0, 0.0, 50_000.0],
                # No uprating of its own: it follows CBO AGI per capita.
                "ssi_reported": [0.0, 0.0, 1_200.0],
                "rent": [0.0, 0.0, 12_000.0],
            }
        ),
        household=pd.DataFrame(
            {"household_id": [1, 2], "household_weight": [10.0, 20.0]}
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2], "tax_unit_weight": [10.0, 20.0]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2], "spm_unit_weight": [10.0, 20.0]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2, 3]}),
        time_period=BASE_YEAR,
    )


def _scaled(path, start, factor):
    """A dict reform multiplying ``path`` by ``factor`` in each year from
    ``start``, so its growth changes only from ``start - 1`` to ``start``."""
    parameter = system.parameters.get_child(path)
    return {
        path: {
            f"{year}-01-01.{year}-12-31": float(parameter(f"{year}-01-01")) * factor
            for year in range(start, 2101)
        }
    }


def _values(series):
    return [(entry.instant_str, entry.value) for entry in series.values_list]


def _column(multi, year, column):
    for table_name, table in zip(multi[year].table_names, multi[year].tables):
        if column in table:
            return table[column].to_numpy()
    raise KeyError(column)


def _assert_same(a, b):
    """Every stored year, table and column holds the same values."""
    assert a.years == b.years
    for year in a.years:
        for name, left, right in zip(
            a[year].table_names, a[year].tables, b[year].tables
        ):
            assert list(left.columns) == list(right.columns), (year, name)
            for column in left.columns:
                np.testing.assert_array_equal(
                    left[column].to_numpy(), right[column].to_numpy(), err_msg=column
                )


def _ratio_to_baseline(multi, baseline, column):
    """Reformed over baseline values by year, for the rows that hold any."""
    held = _column(baseline, BASE_YEAR, column) != 0
    return {
        year: _column(multi, year, column)[held] / _column(baseline, year, column)[held]
        for year in multi.years
    }


def _assert_steps(multi, baseline, column, start, factor):
    """``column`` matches the baseline before ``start`` and is ``factor``
    times it from ``start`` on, in every row."""
    for year, ratio in _ratio_to_baseline(multi, baseline, column).items():
        expected = factor if year >= start else 1.0
        np.testing.assert_allclose(ratio, expected, rtol=1e-12, err_msg=f"{year}")


@pytest.fixture(scope="module")
def baseline():
    return extend_single_year_dataset(_dataset(), system=system)


def test_no_reform_matches_the_default_system_bit_for_bit(baseline):
    sim = Microsimulation(dataset=_dataset())
    assert sim.dataset.years == list(range(BASE_YEAR, LAST_YEAR + 1))
    _assert_same(sim.dataset, baseline)
    # The extension's own default (no ``system=``) is that same system.
    _assert_same(extend_single_year_dataset(_dataset()), baseline)


def test_a_policy_reform_leaves_the_stored_years_unchanged(baseline):
    policy = {
        "gov.usda.snap.categorical_eligibility": {
            "2026-01-01.2100-12-31": ["ssi", "tanf"]
        }
    }
    sim = Microsimulation(dataset=_dataset(), reform=policy)
    _assert_same(sim.dataset, baseline)
    # Its per-capita series hold the default values.
    series = _series_per_person(sim.tax_benefit_system.parameters)
    assert series.keys() == DEFAULT_SERIES.keys()
    for path, node in series.items():
        assert _values(node) == _values(DEFAULT_SERIES[path]), path


@pytest.mark.parametrize(
    "path, start, factor, columns",
    [
        # Social Security ages on the SOI total's per-capita series.
        (SOI_SS, 2026, 1.1, ("social_security_retirement",)),
        # Untagged dollar inputs age on CBO AGI per capita.
        (CBO_AGI, 2027, 1.1, ("ssi_reported",)),
        # Veterans' benefits age on the COLA index itself.
        (SSA_UPRATING, 2027, 1.05, ("veterans_benefits",)),
    ],
)
def test_an_uprating_reform_moves_its_columns_by_the_reformed_growth(
    baseline, path, start, factor, columns
):
    sim = Microsimulation(dataset=_dataset(), reform=_scaled(path, start, factor))
    for column in columns:
        _assert_steps(sim.dataset, baseline, column, start, factor)
    # Every other column and the weights are as without the reform.
    for year in sim.dataset.years:
        for table_name, table in zip(
            sim.dataset[year].table_names, sim.dataset[year].tables
        ):
            for column in table.columns:
                if column not in columns:
                    np.testing.assert_array_equal(
                        table[column].to_numpy(),
                        _column(baseline, year, column),
                        err_msg=f"{year} {column}",
                    )


def _cola_social_security():
    """A dict reform that sets the SOI Social Security total to
    T(2024) * N(y)/N(2024) * C(y)/C(2024) for 2025-2035, where N is the
    population and C is the COLA index, so the per-capita series, and each
    record's benefit, grow with the COLA."""
    total = system.parameters.get_child(SOI_SS)
    population = system.parameters.get_child(POPULATION)
    cola = system.parameters.get_child(SSA_UPRATING)
    base = f"{BASE_YEAR}-01-01"
    return {
        SOI_SS: {
            f"{year}-01-01.{year}-12-31": float(total(base))
            * float(population(f"{year}-01-01") / population(base))
            * float(cola(f"{year}-01-01") / cola(base))
            for year in range(2025, 2036)
        }
    }


def test_a_reform_tying_social_security_to_the_cola_reaches_the_records(baseline):
    sim = Microsimulation(dataset=_dataset(), reform=_cola_social_security())
    cola = system.parameters.get_child(SSA_UPRATING)
    held = _column(baseline, BASE_YEAR, "social_security_retirement") != 0
    start = _column(baseline, BASE_YEAR, "social_security_retirement")[held]
    for year in range(2025, 2036):
        growth = cola(f"{year}-01-01") / cola(f"{BASE_YEAR}-01-01")
        stored = _column(sim.dataset, year, "social_security_retirement")[held]
        np.testing.assert_allclose(stored / start, growth, rtol=1e-12)
    # Without the fix the records kept the default growth, which outpaces
    # the COLA; this check fails if the stored years ignore the reform.
    default = _column(baseline, 2029, "social_security_retirement")[held] / start
    assert not np.allclose(
        default, cola("2029-01-01") / cola(f"{BASE_YEAR}-01-01"), rtol=1e-3
    )


def test_a_population_reform_moves_weights_and_per_capita_amounts(baseline):
    sim = Microsimulation(dataset=_dataset(), reform=_scaled(POPULATION, 2028, 1.02))
    for column in WEIGHTS + ("person_weight",):
        _assert_steps(sim.dataset, baseline, column, 2028, 1.02)
    # Amounts tied to a national total grow per person, so they fall by the
    # same share as the population rises.
    for column in PER_CAPITA_COLUMNS:
        _assert_steps(sim.dataset, baseline, column, 2028, 1 / 1.02)
    for column in ("veterans_benefits", "rent"):
        _assert_steps(sim.dataset, baseline, column, 2028, 1.0)


@pytest.mark.parametrize(
    "path, column",
    [(SOI_SS, "social_security_retirement"), (CBO_AGI, "ssi_reported")],
)
def test_an_open_ended_reform_to_a_national_total_holds_from_its_date(
    baseline, path, column
):
    """A dict reform that sets a national total from one date with no end
    ends the total there. Its per-capita series then holds the value it had
    at that date, so the stored amounts stop growing, as they do after the
    projection's last year. The check that a series is current compares it
    at that date too."""
    value = 1.1 * float(system.parameters.get_child(path)("2026-01-01"))
    sim = Microsimulation(dataset=_dataset(), reform={path: {"2026-01-01": value}})
    population = system.parameters.get_child(POPULATION)
    held = value / population("2026-01-01")
    reformed = sim.tax_benefit_system.parameters.get_child(f"{path}_per_capita")
    default = DEFAULT_SERIES[f"{path}_per_capita"]
    for year, ratio in _ratio_to_baseline(sim.dataset, baseline, column).items():
        at = f"{year}-01-01"
        if year < 2026:
            expected = 1.0
        else:
            assert reformed(at) == pytest.approx(held, rel=1e-12), year
            expected = held / default(at)
            np.testing.assert_array_equal(
                _column(sim.dataset, year, column),
                _column(sim.dataset, 2026, column),
                err_msg=f"{year}",
            )
        np.testing.assert_allclose(ratio, expected, rtol=1e-9, err_msg=f"{year}")


def test_an_open_ended_zero_total_keeps_its_columns_at_zero(baseline):
    """A reform that sets a national total to zero from a date ends growth
    there. The years after it stay at zero, rather than fall back to the
    base year's values each year's frame starts from."""
    sim = Microsimulation(dataset=_dataset(), reform={SOI_SS: {"2026-01-01": 0}})
    column = "social_security_retirement"
    np.testing.assert_array_equal(
        _column(sim.dataset, 2025, column), _column(baseline, 2025, column)
    )
    for year in range(2026, LAST_YEAR + 1):
        assert not _column(sim.dataset, year, column).any(), year


def test_an_input_on_a_missing_series_per_person_fails_closed():
    """An input already pointed at a total's per-capita series cannot age if
    the tree holds the total but not the series, so the extension raises
    rather than carry the column flat."""
    from policyengine_us.model_api import YEAR, Person

    class probe_soi_employment_input(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Input on the SOI employment total"
        uprating = "calibration.gov.irs.soi.employment_income"

    class DeclaresProbeInput(Reform):
        def apply(self):
            self.update_variable(probe_soi_employment_input)

    derived = system.derive_reform_system(DeclaresProbeInput)
    path = per_capita_path(probe_soi_employment_input.uprating)
    assert derived.variables["probe_soi_employment_input"].uprating == path
    parent_path, _, name = path.rpartition(".")
    parent = derived.parameters.get_child(parent_path)
    del parent.children[name]
    delattr(parent, name)
    derived._parameters_at_instant_cache = {}
    dataset = _dataset()
    # Its override names the total, which raises on its own.
    dataset.person = dataset.person.drop(columns=["employment_income"])
    dataset.person["probe_soi_employment_input"] = [100.0, 0.0, 0.0]
    with pytest.raises(
        ValueError, match=f"{path} is missing from the parameter tree, though"
    ):
        extend_single_year_dataset(dataset, end_year=2026, system=derived)
    assert system.parameters.get_child(path)("2026-01-01") > 0


def test_an_instance_with_an_open_ended_total_reads_its_series_at_once():
    """Core calculates a ``Reform`` instance's series again, so an open-ended
    reform to a total moves the total's series per person from that date,
    past the total's last value too."""
    value = 1.1 * float(system.parameters.get_child(SOI_SS)("2026-01-01"))
    instance = Reform.from_dict({SOI_SS: {"2026-01-01": value}}, country_id="us")(
        system
    )
    series = instance.parameters.get_child(per_capita_path(SOI_SS))
    population = instance.parameters.get_child(POPULATION)
    for date in ("2026-01-01", "2030-01-01"):
        assert series(date) == pytest.approx(value / population(date), rel=1e-12)


class _SocialSecurityTotal(Reform):
    """A parametric reform class: it edits parameters in ``apply``.

    It sets values rather than scaling the ones it finds, since a reformed
    simulation applies its reform to a system already built with it.
    """

    def apply(self):
        def modify(parameters):
            for path, values in _scaled(SOI_SS, 2026, 1.1).items():
                for period, value in values.items():
                    start, stop = period.split(".")
                    parameters.get_child(path).update(
                        start=instant(start), stop=instant(stop), value=value
                    )
            return parameters

        self.modify_parameters(modify)


class veterans_benefits(Variable):
    uprating = "gov.bls.cpi.cpi_u"


class _VeteransOnCpi(Reform):
    """A structural reform class: it replaces a variable's uprating path."""

    def apply(self):
        self.update_variable(veterans_benefits)


@pytest.mark.parametrize(
    "reform",
    [
        Reform.from_dict(_scaled(SOI_SS, 2026, 1.1), country_id="us"),
        _SocialSecurityTotal,
    ],
    ids=["from_dict class", "parametric class"],
)
def test_reform_classes_reach_the_data(baseline, reform):
    sim = Microsimulation(dataset=_dataset(), reform=reform)
    _assert_steps(sim.dataset, baseline, "social_security_retirement", 2026, 1.1)


def test_a_structural_reform_class_reaches_the_data(baseline):
    sim = Microsimulation(dataset=_dataset(), reform=_VeteransOnCpi)
    cpi = system.parameters.gov.bls.cpi.cpi_u
    for year in sim.dataset.years:
        expected = 10_000.0 * cpi(f"{year}-01-01") / cpi(f"{BASE_YEAR}-01-01")
        assert _column(sim.dataset, year, "veterans_benefits")[0] == pytest.approx(
            expected, rel=1e-12
        )


def test_a_reformed_cbo_oasi_outlay_series_reaches_the_extended_data():
    """Only a test input reads the by-type dollar total, not a model formula."""
    from policyengine_us.model_api import YEAR, Person

    outlays = "calibration.gov.cbo.oasdi.oasi.outlays.retired_workers"

    class retired_worker_outlays_probe(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Test input uprated by CBO retired-worker outlays"
        uprating = outlays

    class DeclaresProbeInput(Reform):
        def apply(self):
            self.update_variable(retired_worker_outlays_probe)

    dataset = _dataset()
    dataset.person["retired_worker_outlays_probe"] = [100.0, 40.0, 0.0]
    # Synthetic totals, not CBO estimates: $300bn / 300m = $1,000 in
    # 2024; $540bn / 360m = $1,500 in 2025. Thus the input grows by
    # 1.5 (not the total's 1.8): [100, 40, 0] -> [150, 60, 0].
    reform = {
        outlays: {
            "2024-01-01.2024-12-31": 300e9,
            "2025-01-01.2025-12-31": 540e9,
        },
        POPULATION: {
            "2024-01-01.2024-12-31": 300e6,
            "2025-01-01.2025-12-31": 360e6,
        },
    }
    sim = Microsimulation(
        dataset=dataset,
        dataset_end_year=2025,
        reform=(DeclaresProbeInput, reform),
    )
    column = "retired_worker_outlays_probe"
    policy = sim.tax_benefit_system
    path = per_capita_path(outlays)
    assert policy.variables[column].uprating == path
    series = policy.parameters.get_child(path)
    assert series("2024-01-01") == pytest.approx(1_000.0)
    assert series("2025-01-01") == pytest.approx(1_500.0)
    np.testing.assert_allclose(_column(sim.dataset, 2024, column), [100, 40, 0])
    np.testing.assert_allclose(_column(sim.dataset, 2025, column), [150, 60, 0])


def test_a_supplied_system_and_a_reform_age_on_the_reformed_clone(baseline):
    reform = _scaled(SSA_UPRATING, 2027, 1.05)
    sim = Microsimulation(tax_benefit_system=system, dataset=_dataset(), reform=reform)
    _assert_steps(sim.dataset, baseline, "veterans_benefits", 2027, 1.05)
    # Core applied the reform to the simulation's own system after the load.
    assert sim.tax_benefit_system.parameters.gov.ssa.uprating(
        "2030-01-01"
    ) == pytest.approx(1.05 * system.parameters.gov.ssa.uprating("2030-01-01"))


def test_a_supplied_reformed_system_ages_on_its_own_series(baseline):
    reformed = system.derive_reform_system(_scaled(SOI_SS, 2026, 1.1))
    sim = Microsimulation(tax_benefit_system=reformed, dataset=_dataset())
    _assert_steps(sim.dataset, baseline, "social_security_retirement", 2026, 1.1)


def test_a_supplied_reform_instance_ages_on_its_own_series(baseline):
    # Core calculates the instance's series per person again as it builds it.
    instance = Reform.from_dict(_scaled(SOI_SS, 2026, 1.1), country_id="us")(system)
    series = instance.parameters.get_child(per_capita_path(SOI_SS))
    values_before = _values(series)
    assert series("2026-01-01") == pytest.approx(
        1.1 * DEFAULT_SERIES[per_capita_path(SOI_SS)]("2026-01-01"), rel=1e-12
    )
    sim = Microsimulation(tax_benefit_system=instance, dataset=_dataset())
    _assert_steps(sim.dataset, baseline, "social_security_retirement", 2026, 1.1)
    # The caller's instance is left as it was.
    assert _values(instance.parameters.get_child(per_capita_path(SOI_SS))) == (
        values_before
    )


def test_a_supplied_reform_instance_and_a_reform_both_reach_the_data(baseline):
    # The extension and the simulation apply the reform to a clone of the
    # instance, and core calculates the series again after it.
    instance = Reform.from_dict(_scaled(SOI_SS, 2026, 1.1), country_id="us")(system)
    sim = Microsimulation(
        tax_benefit_system=instance,
        dataset=_dataset(),
        reform=_scaled(SOI_SS, 2030, 1.2),
    )
    ratios = _ratio_to_baseline(sim.dataset, baseline, "social_security_retirement")
    for year, ratio in ratios.items():
        expected = 1.0 if year < 2026 else 1.1 if year < 2030 else 1.2
        np.testing.assert_allclose(ratio, expected, rtol=1e-12, err_msg=f"{year}")


def test_a_reform_applied_after_construction_reaches_only_unstored_years():
    """Core calculates the series again after ``apply_reform``, so years after
    the stored ones uprate on the reform; the stored years keep the aging
    they were built with, even where the reform changes their series."""
    reform = _scaled(SOI_SS, 2030, 1.1)
    reform[SOI_SS].update(_scaled(SOI_SS, 2038, 1.2)[SOI_SS])
    unreformed = Microsimulation(dataset=_dataset())
    sim = Microsimulation(dataset=_dataset())
    sim.apply_reform(reform)
    column = "social_security_retirement"
    for year in (2030, LAST_YEAR):
        np.testing.assert_array_equal(
            sim.calculate(column, year).values,
            unreformed.calculate(column, year).values,
            err_msg=f"{year}",
        )
    # 2040 uprates from the last stored year, where the reformed series is
    # 1.1 times the default, to 2040, where it is 1.2 times.
    reformed = sim.calculate(column, 2040).values
    default = unreformed.calculate(column, 2040).values
    held = default != 0
    np.testing.assert_allclose(reformed[held] / default[held], 1.2 / 1.1, rtol=1e-6)


def test_the_baseline_branch_shares_the_reformed_stored_inputs(baseline):
    """A reformed simulation's baseline branch reads the stored years the
    reform aged: it holds the economy fixed and changes only the policy, as
    the behavioral responses that read it require. A standalone baseline
    simulation is the comparison for an economic assumption."""
    sim = Microsimulation(dataset=_dataset(), reform=_scaled(SSA_UPRATING, 2027, 1.05))
    held = _column(baseline, BASE_YEAR, "veterans_benefits") != 0
    # The branch's 2030 values are the reform's aging, not the default's.
    np.testing.assert_allclose(
        sim.baseline.calculate("veterans_benefits", 2030).values[held]
        / _column(baseline, 2030, "veterans_benefits")[held],
        1.05,
        rtol=1e-6,
    )
    for year in (2026, 2030):
        np.testing.assert_array_equal(
            sim.baseline.calculate("veterans_benefits", year).values,
            sim.calculate("veterans_benefits", year).values,
        )
        # Calculated values are float32.
        np.testing.assert_allclose(
            sim.calculate("veterans_benefits", year).values,
            _column(sim.dataset, year, "veterans_benefits"),
            rtol=1e-6,
        )


def test_reformed_simulations_leave_the_shared_system_untouched():
    reform = _scaled(SOI_SS, 2026, 1.1)
    Microsimulation(dataset=_dataset(), reform=reform)
    Microsimulation(tax_benefit_system=system, dataset=_dataset(), reform=reform)
    series = _series_per_person(system.parameters)
    assert series.keys() == DEFAULT_SERIES.keys()
    assert all(series[path] is node for path, node in DEFAULT_SERIES.items())
    assert system.parameters.get_child(per_capita_path(SOI_SS))("2026-01-01") == (
        pytest.approx(
            system.parameters.get_child(SOI_SS)("2026-01-01")
            / system.parameters.get_child(POPULATION)("2026-01-01"),
            rel=1e-12,
        )
    )
    assert system.can_derive_reform_systems()


def _dataset_with_out_of_pocket_spending():
    """The dataset, with a column that follows ``OUT_OF_POCKET``."""
    dataset = _dataset()
    dataset.person["over_the_counter_health_expenses"] = [10_000.0, 0.0, 0.0]
    return dataset


def _assert_recovery_social_security(sim, base_person):
    """The public formulas run on the exact-year legacy and reported inputs."""
    index = sim.tax_benefit_system.parameters.get_child(per_capita_path(SOI_SS))
    growth = index("2027-01-01") / index("2024-01-01")
    sim.set_input(
        "social_security_across_the_board_factor", 2027, np.full(len(base_person), 0.5)
    )
    for public, source in (
        ("social_security_retirement", "social_security_retirement"),
        ("social_security_disability", "social_security_disability_reported"),
    ):
        expected = base_person[source].to_numpy() * growth
        assert sim.get_array(public, 2027) is None
        np.testing.assert_allclose(
            sim.get_array(f"{public}_reported", 2027), expected, rtol=1e-6
        )
        np.testing.assert_allclose(
            sim.calculate(public, 2027, use_weights=False), expected * 0.5, rtol=1e-6
        )


@pytest.mark.parametrize(
    "index_path, year",
    [
        # Some amounts are last stated in 2026, and grow on from that year.
        (SSA_UPRATING, 2026),
        # Some amounts grow from a stated base amount, and need a positive
        # index in 2030 for that year's amount.
        ("gov.irs.uprating", 2030),
    ],
)
def test_a_zero_in_an_index_that_amounts_grow_from_stops_the_build(index_path, year):
    """Core refuses each of these reforms instead of calculating with it."""
    with pytest.raises(ValueError, match="index"):
        system.derive_reform_system({index_path: {f"{year}-01-01.{year}-12-31": 0}})


def test_recovery_year_preserves_structural_ids(tmp_path):
    """A recovery year keeps population IDs and yields formula-based rent."""
    dataset = _dataset_with_out_of_pocket_spending()
    dataset.person["parent_1_id"] = [2, 0, 0]
    dataset.person["pre_subsidy_rent"] = [0.0, 0.0, 12_000.0]
    dataset.person["social_security_disability"] = [0.0, 0.0, 7_000.0]
    dataset.person["social_security_disability_reported"] = [0.0, 0.0, 3_000.0]
    sim = Microsimulation(
        dataset=dataset,
        dataset_end_year=2026,
        reform=OUT_OF_POCKET_ZERO_2026,
    )
    index = sim.tax_benefit_system.parameters.get_child(OUT_OF_POCKET)
    assert index("2026-01-01") == 0
    assert sim.dataset.years == [2024, 2025, 2026, 2027]
    column = "over_the_counter_health_expenses"
    assert not sim.calculate(column, 2026).values.any()
    for year in (2027, 2030):
        expected = 10_000 * index(f"{year}-01-01") / index("2024-01-01")
        assert sim.calculate(column, year).values[0] == pytest.approx(
            expected, rel=1e-6
        ), year
    added = sim.dataset[2027].person
    assert "rent" not in added
    assert added.person_id.tolist() == [1, 2, 3]
    np.testing.assert_array_equal(sim.calculate("person_id", 2027).values, [1, 2, 3])
    first_parent, _ = co_resident_parent_indices(sim.persons, period(2027))
    assert first_parent[0] == 1
    _assert_recovery_social_security(sim, dataset.person)
    # The renter is the only member of the second SPM unit.
    sim.set_input("housing_assistance", 2027, np.array([0.0, 1_000_000.0]))
    assert sim.calculate("rent", 2026).values[2] > 0
    assert sim.calculate("pre_subsidy_rent", 2027).values[2] > 0
    assert not sim.calculate("rent", 2027).values.any()

    ages = {year: sim.calculate("age", year).values.copy() for year in (2024, 2027)}
    extended = sim.dataset
    policy = sim.tax_benefit_system
    # The chunks can borrow the reform policy without retaining the full model.
    policy.simulation = None
    del sim
    gc.collect()

    path = tmp_path / "recovery.h5"
    extended.save(path)

    def factory(dataset):
        assert dataset.years == [2024, 2025, 2026, 2027]
        return Microsimulation(dataset=dataset, tax_benefit_system=policy)

    for source in (extended, path):
        for year, expected in ages.items():
            result = calculate_chunked(factory, "age", year, 1, dataset=source)
            np.testing.assert_array_equal(result.entities["person"].age, expected)


def test_recovery_year_preserves_required_input_semantics():
    dataset = _dataset_with_out_of_pocket_spending()
    dataset.person["is_female"] = [True, False, True]
    policy = system.derive_reform_system(OUT_OF_POCKET_ZERO_2026)
    policy.auto_carry_over_input_variables = False

    def values(end_year):
        sim = Microsimulation(
            dataset=dataset, dataset_end_year=end_year, tax_benefit_system=policy
        )
        assert sim.dataset.years == [2024, 2025, 2026, 2027]
        assert not sim.tax_benefit_system.auto_carry_over_input_variables
        return (
            sim.calculate(
                "medicaid_ltss_age_explicit_marker", 2027, use_weights=False
            ).tolist(),
            sim.calculate("is_female", 2027, use_weights=False).tolist(),
        )

    fully_stored = values(2027)
    gc.collect()
    assert fully_stored == ([True, True, True], [True, False, True])
    assert values(2026) == fully_stored


def test_recovery_preserves_constructor_migrated_state():
    dataset = _dataset_with_out_of_pocket_spending()
    dataset.household["state_code_str"] = ["NY", "TX"]
    policy = system.derive_reform_system(OUT_OF_POCKET_ZERO_2026)
    policy.auto_carry_over_input_variables = False

    def states(end_year):
        sim = Microsimulation(
            dataset=dataset, dataset_end_year=end_year, tax_benefit_system=policy
        )
        assert sim.dataset.years == [2024, 2025, 2026, 2027]
        assert not sim.tax_benefit_system.auto_carry_over_input_variables
        # Outside a calculation, calculate decodes enums to their names.
        state_codes = sim.calculate(
            "state_code", 2027, use_weights=False, decode_enums=True
        )
        return state_codes.tolist()

    fully_stored = states(2027)
    gc.collect()
    assert fully_stored == ["NY", "TX"]
    assert states(2026) == fully_stored


def test_with_no_zero_the_stored_years_end_where_asked():
    multi = extend_single_year_dataset(_dataset(), end_year=2026, system=system)
    assert multi.years == [2024, 2025, 2026]
