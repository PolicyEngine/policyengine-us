"""
Tests for extend_single_year_dataset and its internal helpers.

Importing policyengine_us builds the default system once per process.
Most tests then age mock systems, so they neither build nor age on the full
model again; ``TestDefaultHorizon`` and the default end-year fallback read
the default system.
"""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_us.data.dataset_schema import (
    USSingleYearDataset,
    USMultiYearDataset,
)
from policyengine_us.data.economic_assumptions import (
    _apply_single_year_uprating,
    _apply_uprating,
    _get_default_end_year,
    _resolve_parameter,
    get_parameter_last_year,
)
from policyengine_us.tests.microsimulation.data.fixtures.test_extend_single_year_dataset import (  # noqa: E501
    BASE_YEAR,
    END_YEAR_SHORT,
    END_YEAR_EXPLICIT,
    NUM_PERSONS,
    NUM_HOUSEHOLDS,
    EMPLOYMENT_INCOME_BASE,
    EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025,
    EMPLOYMENT_INCOME_GROWTH_FACTOR_2025_TO_2026,
    CPI_U_GROWTH_FACTOR_2024_TO_2025,
    AGE_BASE,
    RENT_BASE,
    EMPLOYMENT_INCOME_UPRATING,
    EMPLOYMENT_INCOME_PARAM_VALUES,
    RENT_UPRATING,
    CPI_U_PARAM_VALUES,
    INVALID_UPRATING_PATH,
    build_mock_parameters,
    build_single_year_dataset,
    call_extend_with_mock_system,
    make_mock_super_init,
    MockVariable,
    MockSystem,
    mock_system,  # pytest fixture — must be imported for collection
    base_dataset,  # pytest fixture — must be imported for collection
)


# ---------------------------------------------------------------------------
# _resolve_parameter
# ---------------------------------------------------------------------------


class TestResolveParameter:
    def test_given_valid_dotted_path_then_returns_parameter(self):
        # Given
        params = build_mock_parameters(
            {EMPLOYMENT_INCOME_UPRATING: EMPLOYMENT_INCOME_PARAM_VALUES}
        )

        # When
        result = _resolve_parameter(params, EMPLOYMENT_INCOME_UPRATING)

        # Then
        assert result is not None
        assert result("2024-01-01") == 100.0

    def test_given_invalid_path_then_returns_none(self):
        # Given
        params = build_mock_parameters(
            {EMPLOYMENT_INCOME_UPRATING: EMPLOYMENT_INCOME_PARAM_VALUES}
        )

        # When
        result = _resolve_parameter(params, INVALID_UPRATING_PATH)

        # Then
        assert result is None

    def test_given_partial_valid_path_then_returns_none(self):
        # Given
        params = build_mock_parameters(
            {EMPLOYMENT_INCOME_UPRATING: EMPLOYMENT_INCOME_PARAM_VALUES}
        )

        # When — path exists partially but not fully
        result = _resolve_parameter(params, "calibration.gov.nonexistent")

        # Then
        assert result is None


# ---------------------------------------------------------------------------
# _apply_single_year_uprating
# ---------------------------------------------------------------------------


class TestApplySingleYearUprating:
    def test_given_uprated_variable_then_values_scaled_by_growth_factor(
        self, base_dataset, mock_system
    ):
        # Given
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset

        # When
        _apply_single_year_uprating(current, previous, mock_system)

        # Then
        expected = EMPLOYMENT_INCOME_BASE * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025
        np.testing.assert_allclose(current.person["employment_income"].values, expected)

    def test_given_variable_without_uprating_then_values_unchanged(
        self, base_dataset, mock_system
    ):
        # Given
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset

        # When
        _apply_single_year_uprating(current, previous, mock_system)

        # Then — age has no uprating, should be unchanged
        np.testing.assert_array_equal(current.person["age"].values, AGE_BASE)

    def test_given_computed_variable_with_microdata_override_then_values_scaled(
        self, base_dataset
    ):
        # Given
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset
        variables = {
            "employment_income": MockVariable("employment_income", uprating=None)
        }
        system = MockSystem(
            variables=variables,
            parameters=build_mock_parameters(
                {EMPLOYMENT_INCOME_UPRATING: EMPLOYMENT_INCOME_PARAM_VALUES}
            ),
        )

        # When
        _apply_single_year_uprating(current, previous, system)

        # Then
        expected = EMPLOYMENT_INCOME_BASE * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025
        np.testing.assert_allclose(current.person["employment_income"].values, expected)

    def test_given_legacy_partnership_s_corp_column_then_values_scaled(
        self, base_dataset
    ):
        # Given
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset.copy()
        current.person["partnership_s_corp_income"] = np.array([100.0] * NUM_PERSONS)
        previous.person["partnership_s_corp_income"] = np.array([100.0] * NUM_PERSONS)
        variables = {
            "partnership_s_corp_income": MockVariable(
                "partnership_s_corp_income", uprating=None
            )
        }
        partnership_s_corp_uprating = (
            "calibration.gov.irs.soi.partnership_s_corp_income"
        )
        system = MockSystem(
            variables=variables,
            parameters=build_mock_parameters(
                {partnership_s_corp_uprating: EMPLOYMENT_INCOME_PARAM_VALUES}
            ),
        )

        # When
        _apply_single_year_uprating(current, previous, system)

        # Then
        np.testing.assert_allclose(
            current.person["partnership_s_corp_income"].values,
            np.array([110.0] * NUM_PERSONS),
        )

    def test_given_household_variable_with_uprating_then_values_scaled(
        self, base_dataset, mock_system
    ):
        # Given
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset

        # When
        _apply_single_year_uprating(current, previous, mock_system)

        # Then — rent is uprated by CPI-U less food and energy
        expected = RENT_BASE * CPI_U_GROWTH_FACTOR_2024_TO_2025
        np.testing.assert_allclose(current.household["rent"].values, expected)

    def test_given_variable_not_in_system_then_values_unchanged(self, mock_system):
        # Given — add a column the system doesn't know about
        person_df = pd.DataFrame(
            {
                "person_id": [1, 2],
                "employment_income": [50_000.0, 60_000.0],
                "mystery_column": [999.0, 888.0],
            }
        )
        current = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR + 1,
        )
        previous = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )

        # When
        _apply_single_year_uprating(current, previous, mock_system)

        # Then — mystery_column should be untouched
        np.testing.assert_array_equal(
            current.person["mystery_column"].values,
            [999.0, 888.0],
        )

    def test_given_uprating_path_unresolvable_then_values_unchanged(self):
        # Given — variable has an uprating path that doesn't exist in params
        variables = {
            "bad_variable": MockVariable("bad_variable", uprating=INVALID_UPRATING_PATH)
        }
        system = MockSystem(
            variables=variables,
            parameters=build_mock_parameters({}),
        )

        person_df = pd.DataFrame(
            {
                "person_id": [1],
                "bad_variable": [42.0],
            }
        )
        current = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR + 1,
        )
        previous = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )

        # When
        _apply_single_year_uprating(current, previous, system)

        # Then
        assert current.person["bad_variable"].values[0] == 42.0

    def test_given_previous_param_value_zero_then_values_unchanged(self):
        # Given — parameter value is 0 for the previous year (avoid div-by-zero)
        variables = {"some_income": MockVariable("some_income", uprating="test.param")}
        system = MockSystem(
            variables=variables,
            parameters=build_mock_parameters(
                {"test.param": {"2024-01-01": 0.0, "2025-01-01": 100.0}}
            ),
        )

        person_df = pd.DataFrame(
            {
                "person_id": [1],
                "some_income": [5_000.0],
            }
        )
        current = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR + 1,
        )
        previous = USSingleYearDataset(
            person=person_df.copy(),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )

        # When
        _apply_single_year_uprating(current, previous, system)

        # Then — no division by zero, value unchanged
        assert current.person["some_income"].values[0] == 5_000.0

    def test_given_zero_base_values_then_uprating_preserves_zeros(
        self, base_dataset, mock_system
    ):
        # Given — person index 7 has employment_income = 0
        current = base_dataset.copy()
        current.time_period = str(BASE_YEAR + 1)
        previous = base_dataset

        # When
        _apply_single_year_uprating(current, previous, mock_system)

        # Then — 0 * any_factor = 0
        assert current.person["employment_income"].values[7] == 0.0


# ---------------------------------------------------------------------------
# extend_single_year_dataset (end-to-end with mocked system)
# ---------------------------------------------------------------------------


class TestExtendSingleYearDataset:
    def test_given_base_year_and_end_year_then_correct_number_of_years(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then
        expected_years = list(range(BASE_YEAR, END_YEAR_SHORT + 1))
        assert result.years == expected_years

    def test_given_base_year_equals_end_year_then_single_year_returned(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=BASE_YEAR
        )

        # Then
        assert result.years == [BASE_YEAR]

    def test_given_explicit_end_year_2035_then_extends_correctly(self):
        # Given — need param values through END_YEAR_EXPLICIT
        extended_values = {
            f"{y}-01-01": 100.0 * (1.1 ** (y - BASE_YEAR))
            for y in range(BASE_YEAR, END_YEAR_EXPLICIT + 1)
        }
        cpi_values = {
            f"{y}-01-01": 300.0 * (1.03 ** (y - BASE_YEAR))
            for y in range(BASE_YEAR, END_YEAR_EXPLICIT + 1)
        }
        system = MockSystem(
            parameters=build_mock_parameters(
                {
                    EMPLOYMENT_INCOME_UPRATING: extended_values,
                    RENT_UPRATING: cpi_values,
                }
            )
        )
        dataset = build_single_year_dataset()

        # When
        result = call_extend_with_mock_system(
            system, dataset, end_year=END_YEAR_EXPLICIT
        )

        # Then
        assert result.years == list(range(BASE_YEAR, END_YEAR_EXPLICIT + 1))

    def test_given_extended_dataset_then_base_year_values_unchanged(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — base year data should match original
        base = result[BASE_YEAR]
        np.testing.assert_array_equal(
            base.person["employment_income"].values,
            EMPLOYMENT_INCOME_BASE,
        )
        np.testing.assert_array_equal(base.person["age"].values, AGE_BASE)
        np.testing.assert_array_equal(base.household["rent"].values, RENT_BASE)

    def test_given_extended_dataset_then_year_one_correctly_uprated(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then
        year_one = result[BASE_YEAR + 1]
        expected = EMPLOYMENT_INCOME_BASE * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025
        np.testing.assert_allclose(
            year_one.person["employment_income"].values, expected
        )

    def test_given_extended_dataset_then_year_two_chains_uprating(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — year 2 should be uprated from year 1, not from base
        expected = (
            EMPLOYMENT_INCOME_BASE
            * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025
            * EMPLOYMENT_INCOME_GROWTH_FACTOR_2025_TO_2026
        )
        year_two = result[BASE_YEAR + 2]
        np.testing.assert_allclose(
            year_two.person["employment_income"].values, expected
        )

    def test_given_extended_dataset_then_non_uprated_variable_same_all_years(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — age has no uprating, identical across all years
        for year in result.years:
            np.testing.assert_array_equal(result[year].person["age"].values, AGE_BASE)

    def test_given_claim_year_reports_then_only_base_year_keeps_them(
        self, base_dataset, mock_system
    ):
        # Given one year's Washington property tax claim
        reports = {
            "wa_pte_reported_combined_disposable_income": 25_000.0,
            "wa_pte_assessor_approved_value": 200_000.0,
            "wa_pte_reported_tier": 1,
        }
        for name, amount in reports.items():
            base_dataset.tax_unit[name] = amount

        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — a copy in a later year would read as a new report
        for name, amount in reports.items():
            assert (result[BASE_YEAR].tax_unit[name] == amount).all()
            for year in range(BASE_YEAR + 1, END_YEAR_SHORT + 1):
                assert name not in result[year].tax_unit

    def test_given_extended_dataset_then_row_counts_preserved(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — every year has the same number of rows per entity
        for year in result.years:
            ds = result[year]
            assert len(ds.person) == NUM_PERSONS
            assert len(ds.household) == NUM_HOUSEHOLDS

    def test_given_extended_dataset_then_each_year_has_correct_time_period(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then
        for year in result.years:
            assert int(result[year].time_period) == year

    def test_given_extended_dataset_then_result_is_multi_year_dataset(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then
        assert isinstance(result, USMultiYearDataset)
        assert result.data_format == "time_period_arrays"

    def test_given_extended_dataset_then_input_dataset_not_mutated(self, mock_system):
        # Given
        dataset = build_single_year_dataset()
        original_values = dataset.person["employment_income"].values.copy()

        # When
        call_extend_with_mock_system(mock_system, dataset, end_year=END_YEAR_SHORT)

        # Then — original dataset should be untouched
        np.testing.assert_array_equal(
            dataset.person["employment_income"].values,
            original_values,
        )

    def test_given_multiple_entities_uprated_then_all_apply_correctly(
        self, base_dataset, mock_system
    ):
        # When
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then — both person (employment_income) and household (rent) uprated
        year_one = result[BASE_YEAR + 1]
        np.testing.assert_allclose(
            year_one.person["employment_income"].values,
            EMPLOYMENT_INCOME_BASE * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025,
        )
        np.testing.assert_allclose(
            year_one.household["rent"].values,
            RENT_BASE * CPI_U_GROWTH_FACTOR_2024_TO_2025,
        )

    def test_given_end_year_before_start_year_then_raises_value_error(
        self, base_dataset, mock_system
    ):
        # When / Then
        with pytest.raises(ValueError, match="end_year.*must be >= dataset base year"):
            call_extend_with_mock_system(
                mock_system, base_dataset, end_year=BASE_YEAR - 1
            )


# ---------------------------------------------------------------------------
# USMultiYearDataset.__init__ validation
# ---------------------------------------------------------------------------


class TestUSMultiYearDatasetInit:
    def test_given_neither_arg_then_raises_value_error(self):
        # When / Then
        with pytest.raises(
            ValueError, match="Must provide either datasets or file_path"
        ):
            USMultiYearDataset()

    def test_given_both_args_then_raises_value_error(self, base_dataset, tmp_path):
        # Given
        path = str(tmp_path / "test.h5")
        base_dataset.save(path)

        # When / Then
        with pytest.raises(
            ValueError,
            match="Provide either datasets or file_path, not both",
        ):
            USMultiYearDataset(datasets=[base_dataset], file_path=path)


# ---------------------------------------------------------------------------
# USSingleYearDataset.load() duplicate column detection
# ---------------------------------------------------------------------------


class TestSingleYearDatasetLoad:
    def test_load_raises_on_duplicate_column_names(self):
        # Given — both person and household have column 'shared_col'
        person_df = pd.DataFrame(
            {
                "person_id": [1, 2],
                "shared_col": [100.0, 200.0],
            }
        )
        household_df = pd.DataFrame(
            {
                "household_id": [1],
                "shared_col": [999.0],
            }
        )
        ds = USSingleYearDataset(
            person=person_df,
            household=household_df,
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        )

        # When / Then
        with pytest.raises(ValueError, match="Duplicate column 'shared_col'"):
            ds.load()

    def test_load_returns_all_entity_columns(self, base_dataset):
        # When
        data = base_dataset.load()

        # Then
        assert "person_id" in data
        assert "employment_income" in data
        assert "household_id" in data
        assert "rent" in data
        assert "tax_unit_id" in data
        np.testing.assert_array_equal(data["employment_income"], EMPLOYMENT_INCOME_BASE)


# ---------------------------------------------------------------------------
# USMultiYearDataset.load() duplicate column detection
# ---------------------------------------------------------------------------


class TestMultiYearDatasetLoad:
    def test_load_raises_on_duplicate_column_across_entities(self):
        # Given — both person and household have column 'shared_col'
        person_df = pd.DataFrame(
            {
                "person_id": [1, 2],
                "shared_col": [100.0, 200.0],
            }
        )
        household_df = pd.DataFrame(
            {
                "household_id": [1],
                "shared_col": [999.0],
            }
        )
        ds = USSingleYearDataset(
            person=person_df,
            household=household_df,
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2024,
        )
        multi = USMultiYearDataset(datasets=[ds])

        # When / Then
        with pytest.raises(ValueError, match="Duplicate column 'shared_col'"):
            multi.load()


# ---------------------------------------------------------------------------
# _is_hdfstore_format
# ---------------------------------------------------------------------------


class TestIsHdfstoreFormat:
    def test_entity_level_file_returns_true(self, base_dataset, tmp_path):
        # Given
        path = str(tmp_path / "entity_level.h5")
        base_dataset.save(path)

        # When / Then
        from policyengine_us.system import _is_hdfstore_format

        assert _is_hdfstore_format(path) is True

    def test_variable_level_file_returns_false(self, tmp_path):
        # Given — create a variable-centric h5py file
        import h5py

        path = str(tmp_path / "variable_level.h5")
        with h5py.File(path, "w") as f:
            f.create_dataset("employment_income", data=np.array([50_000.0]))
            f.create_dataset("age", data=np.array([25.0]))

        # When / Then
        from policyengine_us.system import _is_hdfstore_format

        assert _is_hdfstore_format(path) is False

    def test_nonexistent_file_returns_false(self):
        # When / Then
        from policyengine_us.system import _is_hdfstore_format

        assert _is_hdfstore_format("/nonexistent/path.h5") is False


# ---------------------------------------------------------------------------
# _resolve_dataset_path
# ---------------------------------------------------------------------------


class TestResolveDatasetPath:
    def test_nonexistent_path_raises_file_not_found(self):
        # When / Then
        from policyengine_us.system import _resolve_dataset_path

        with pytest.raises(FileNotFoundError, match="Dataset file not found"):
            _resolve_dataset_path("/nonexistent/path/file.h5")

    def test_existing_path_returns_path(self, base_dataset, tmp_path):
        # Given
        path = str(tmp_path / "test.h5")
        base_dataset.save(path)

        # When
        from policyengine_us.system import _resolve_dataset_path

        result = _resolve_dataset_path(path)

        # Then
        assert result == path


# ---------------------------------------------------------------------------
# File I/O roundtrips
# ---------------------------------------------------------------------------


class TestFileIORoundtrips:
    def test_single_year_save_and_load_roundtrip(self, base_dataset, tmp_path):
        # Given
        path = str(tmp_path / "single_year.h5")

        # When
        base_dataset.save(path)
        loaded = USSingleYearDataset(file_path=path)

        # Then
        assert loaded.time_period == base_dataset.time_period
        for name in base_dataset.table_names:
            original = getattr(base_dataset, name)
            reloaded = getattr(loaded, name)
            if len(original) > 0:
                pd.testing.assert_frame_equal(reloaded, original)

    def test_multi_year_save_and_load_roundtrip(
        self, base_dataset, mock_system, tmp_path
    ):
        # Given
        multi = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )
        path = str(tmp_path / "multi_year.h5")

        # When
        multi.save(path)
        loaded = USMultiYearDataset(file_path=path)

        # Then
        assert loaded.years == multi.years
        for year in multi.years:
            original = multi[year]
            reloaded = loaded[year]
            assert reloaded.time_period == original.time_period
            for name in original.table_names:
                orig_df = getattr(original, name)
                load_df = getattr(reloaded, name)
                if len(orig_df) > 0:
                    pd.testing.assert_frame_equal(load_df, orig_df)

    def test_multi_year_load_returns_time_period_arrays(
        self, base_dataset, mock_system
    ):
        # Given
        multi = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # When
        data = multi.load()

        # Then — keys are column names, values are {year: array}
        assert "employment_income" in data
        assert set(data["employment_income"].keys()) == set(
            range(BASE_YEAR, END_YEAR_SHORT + 1)
        )
        np.testing.assert_array_equal(
            data["employment_income"][BASE_YEAR],
            EMPLOYMENT_INCOME_BASE,
        )


# ---------------------------------------------------------------------------
# USSingleYearDataset edge cases (Suggestion 13)
# ---------------------------------------------------------------------------


class TestUSSingleYearDatasetEdgeCases:
    def test_missing_required_person_df_raises(self):
        with pytest.raises(ValueError, match="Must provide either a file path"):
            USSingleYearDataset(
                household=pd.DataFrame({"household_id": [1]}),
                tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            )

    def test_missing_required_household_df_raises(self):
        with pytest.raises(ValueError, match="Must provide either a file path"):
            USSingleYearDataset(
                person=pd.DataFrame({"person_id": [1]}),
                tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            )

    def test_missing_required_tax_unit_df_raises(self):
        with pytest.raises(ValueError, match="Must provide either a file path"):
            USSingleYearDataset(
                person=pd.DataFrame({"person_id": [1]}),
                household=pd.DataFrame({"household_id": [1]}),
            )

    def test_non_h5_extension_raises(self):
        with pytest.raises(ValueError, match="must end with '.h5'"):
            USSingleYearDataset.validate_file_path("foo.csv")

    def test_validate_file_path_with_raise_exception_false_returns_false(self):
        assert (
            USSingleYearDataset.validate_file_path("foo.csv", raise_exception=False)
            is False
        )

    def test_file_not_found_raises(self):
        with pytest.raises(FileNotFoundError, match="File not found"):
            USSingleYearDataset.validate_file_path("/nonexistent/path.h5")

    def test_file_not_found_with_raise_exception_false_returns_false(self):
        assert (
            USSingleYearDataset.validate_file_path(
                "/nonexistent/path.h5", raise_exception=False
            )
            is False
        )

    def test_name_property(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2025,
        )
        assert ds.name == "us_single_year_2025"

    def test_label_property(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2025,
        )
        assert ds.label == "US Single Year Dataset (2025)"

    def test_file_path_property_returns_none(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        )
        assert ds.file_path is None


# ---------------------------------------------------------------------------
# USMultiYearDataset edge cases (Suggestion 13)
# ---------------------------------------------------------------------------


class TestUSMultiYearDatasetEdgeCases:
    def test_non_single_year_dataset_in_list_raises_type_error(self):
        with pytest.raises(
            TypeError,
            match="All items in datasets must be of type USSingleYearDataset",
        ):
            USMultiYearDataset(datasets=[{"not": "a dataset"}])

    def test_get_year_nonexistent_raises_value_error(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2024,
        )
        multi = USMultiYearDataset(datasets=[ds])
        with pytest.raises(ValueError, match="No dataset found for year 9999"):
            multi.get_year(9999)

    def test_name_property(self):
        ds_a = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2024,
        )
        ds_b = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2026,
        )
        multi = USMultiYearDataset(datasets=[ds_a, ds_b])
        assert multi.name == "us_multi_year_2024_2026"

    def test_label_property(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2024,
        )
        multi = USMultiYearDataset(datasets=[ds])
        assert multi.label == "US Multi Year Dataset (2024-2024)"

    def test_file_path_property_returns_none(self):
        ds = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=2024,
        )
        multi = USMultiYearDataset(datasets=[ds])
        assert multi.file_path is None


# ---------------------------------------------------------------------------
# _resolve_dataset_path: hf:// URL mock test
# ---------------------------------------------------------------------------


class TestResolveDatasetPathHfUrl:
    def test_hf_url_calls_download(self, monkeypatch):
        """Verify hf:// URLs dispatch to the HuggingFace download path."""
        from policyengine_us import system as system_module

        mock_local_path = "/tmp/mock_downloaded.h5"

        monkeypatch.setattr(
            system_module,
            "_resolve_dataset_path",
            lambda ds: self._patched_resolve(ds, monkeypatch, mock_local_path),
        )

        # Test the actual function directly instead
        import policyengine_core.tools.hugging_face as hf_module

        monkeypatch.setattr(
            hf_module,
            "parse_hf_url",
            lambda url: ("policyengine", "test-repo", "file.h5", None),
        )
        monkeypatch.setattr(
            hf_module,
            "download_huggingface_dataset",
            lambda repo, repo_filename, version: mock_local_path,
        )

        from policyengine_us.system import _resolve_dataset_path

        result = _resolve_dataset_path("hf://policyengine/test-repo/file.h5")
        assert result == mock_local_path

    @staticmethod
    def _patched_resolve(ds, monkeypatch, mock_path):
        """Helper — not used directly, kept for clarity."""
        return mock_path


# ---------------------------------------------------------------------------
# Legacy h5py format backward compatibility
# ---------------------------------------------------------------------------


class TestLegacyH5pyFormatCompat:
    def test_variable_centric_file_not_treated_as_entity_level(self, tmp_path):
        """End-to-end: a legacy h5py variable-centric file should not
        be detected as entity-level HDFStore format, ensuring it passes
        through to core's default dataset handling unchanged."""
        import h5py
        from policyengine_us.system import (
            _resolve_dataset_path,
            _is_hdfstore_format,
        )

        path = str(tmp_path / "legacy.h5")
        with h5py.File(path, "w") as f:
            f.create_dataset("employment_income/2024", data=np.array([50_000.0]))
            f.create_dataset("age/2024", data=np.array([30.0]))

        resolved = _resolve_dataset_path(path)
        assert resolved == path
        assert _is_hdfstore_format(resolved) is False


# ---------------------------------------------------------------------------
# Microsimulation.__init__ dataset routing integration tests
# ---------------------------------------------------------------------------


class TestMicrosimulationDatasetRouting:
    """Verify the 3 dataset input paths in Microsimulation.__init__
    reach the correct branch without loading the full tax-benefit system."""

    def test_string_hdfstore_path_triggers_extend(
        self, base_dataset, tmp_path, monkeypatch
    ):
        path = str(tmp_path / "entity_level.h5")
        base_dataset.save(path)

        extend_called = {"value": False}
        original_dataset = [None]

        def mock_extend(ds, **kwargs):
            extend_called["value"] = True
            original_dataset[0] = ds
            return USMultiYearDataset(datasets=[ds])

        monkeypatch.setattr(
            "policyengine_us.data.economic_assumptions.extend_single_year_dataset",
            mock_extend,
        )

        from policyengine_us import system as system_module

        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        sim = system_module.Microsimulation(dataset=path)
        assert extend_called["value"] is True
        assert isinstance(original_dataset[0], USSingleYearDataset)

    def test_string_hdfstore_path_passes_dataset_end_year(
        self, base_dataset, tmp_path, monkeypatch
    ):
        path = str(tmp_path / "entity_level.h5")
        base_dataset.save(path)
        captured_end_year = [None]

        def mock_extend(ds, *, end_year=None, **kwargs):
            captured_end_year[0] = end_year
            return USMultiYearDataset(datasets=[ds])

        monkeypatch.setattr(
            "policyengine_us.data.economic_assumptions.extend_single_year_dataset",
            mock_extend,
        )

        from policyengine_us import system as system_module

        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        system_module.Microsimulation(dataset=path, dataset_end_year=BASE_YEAR)
        assert captured_end_year[0] == BASE_YEAR

    def test_single_year_dataset_triggers_extend(self, base_dataset, monkeypatch):
        extend_called = {"value": False}

        def mock_extend(ds, **kwargs):
            extend_called["value"] = True
            return USMultiYearDataset(datasets=[ds])

        monkeypatch.setattr(
            "policyengine_us.data.economic_assumptions.extend_single_year_dataset",
            mock_extend,
        )

        from policyengine_us import system as system_module

        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        sim = system_module.Microsimulation(dataset=base_dataset)
        assert extend_called["value"] is True

    def test_single_year_dataset_passes_dataset_end_year(
        self, base_dataset, monkeypatch
    ):
        captured_end_year = [None]

        def mock_extend(ds, *, end_year=None, **kwargs):
            captured_end_year[0] = end_year
            return USMultiYearDataset(datasets=[ds])

        monkeypatch.setattr(
            "policyengine_us.data.economic_assumptions.extend_single_year_dataset",
            mock_extend,
        )

        from policyengine_us import system as system_module

        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        system_module.Microsimulation(dataset=base_dataset, dataset_end_year=BASE_YEAR)
        assert captured_end_year[0] == BASE_YEAR

    def test_multi_year_dataset_passes_through(self, base_dataset, monkeypatch):
        multi = USMultiYearDataset(datasets=[base_dataset])

        extend_called = {"value": False}

        def mock_extend(ds, **kwargs):
            extend_called["value"] = True
            return multi

        monkeypatch.setattr(
            "policyengine_us.data.economic_assumptions.extend_single_year_dataset",
            mock_extend,
        )

        from policyengine_us import system as system_module

        captured_dataset = [None]

        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module, captured=captured_dataset),
        )

        sim = system_module.Microsimulation(dataset=multi)
        assert extend_called["value"] is False
        assert captured_dataset[0] is multi

    def test_multi_year_dataset_rejects_dataset_end_year(
        self, base_dataset, monkeypatch
    ):
        from policyengine_us import system as system_module

        multi = USMultiYearDataset(datasets=[base_dataset])
        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        with pytest.raises(
            ValueError, match="applies only to entity-level single-year datasets"
        ):
            system_module.Microsimulation(dataset=multi, dataset_end_year=BASE_YEAR)

    def test_legacy_h5_rejects_dataset_end_year(self, tmp_path, monkeypatch):
        import h5py

        from policyengine_us import system as system_module

        path = str(tmp_path / "legacy.h5")
        with h5py.File(path, "w") as file:
            file.create_dataset("employment_income/2024", data=np.array([50_000.0]))
        monkeypatch.setattr(
            system_module.CoreMicrosimulation,
            "__init__",
            make_mock_super_init(system_module),
        )

        with pytest.raises(
            ValueError, match="applies only to entity-level single-year datasets"
        ):
            system_module.Microsimulation(dataset=path, dataset_end_year=BASE_YEAR)


# ---------------------------------------------------------------------------
# save() append-mode regression
# ---------------------------------------------------------------------------


class TestSaveAppendRegression:
    def test_save_twice_does_not_duplicate_rows(self, base_dataset, tmp_path):
        """Saving to the same path twice should overwrite, not append."""
        path = str(tmp_path / "test.h5")
        base_dataset.save(path)
        base_dataset.save(path)

        loaded = USSingleYearDataset(file_path=path)
        assert len(loaded.person) == len(base_dataset.person)


# ---------------------------------------------------------------------------
# get_parameter_last_year utility
# ---------------------------------------------------------------------------


class TestGetParameterLastYear:
    def test_returns_latest_year_from_yaml(self, tmp_path):
        yaml_content = {
            "values": {
                "2024-01-01": 100.0,
                "2026-01-01": 121.0,
                "2035-02-01": 407.3,
                "2025-06-01": 110.0,
            }
        }
        yaml_file = tmp_path / "param.yaml"
        import yaml

        yaml_file.write_text(yaml.dump(yaml_content))

        class FakeParam:
            file_path = str(yaml_file)

        assert get_parameter_last_year(FakeParam()) == 2035

    def test_single_value_yaml(self, tmp_path):
        yaml_content = {"values": {"2024-01-01": 100.0}}
        yaml_file = tmp_path / "param.yaml"
        import yaml

        yaml_file.write_text(yaml.dump(yaml_content))

        class FakeParam:
            file_path = str(yaml_file)

        assert get_parameter_last_year(FakeParam()) == 2024

    def test_with_real_cpi_u_parameter(self):
        """Verify get_parameter_last_year works on the actual CPI-U
        parameter YAML, returning 2036 (not 2100, to which core calculates
        the series)."""
        from policyengine_us.system import system

        cpi_u = _resolve_parameter(system.parameters, "gov.bls.cpi.cpi_u")
        last_year = get_parameter_last_year(cpi_u)
        # CPI-U YAML currently extends to 2036 (CBO's February 2026
        # projections); if the YAML is updated, this assertion should be
        # updated to match.
        assert last_year == 2036


# ---------------------------------------------------------------------------
# Shallow-copy extension (copy-on-write fast path)
# ---------------------------------------------------------------------------


class TestShallowExtension:
    """Regression tests for the shallow-copy dataset extension.

    The extension previously deep-copied every entity DataFrame once per
    projected year and then deep-copied the whole multi-year set again in
    _apply_uprating. Under pandas copy-on-write the year frames are now
    shallow copies of the base year; these tests pin down that the change
    is invisible in values (equivalence, isolation) while the buffer
    sharing that makes it fast actually happens (sharing).
    """

    def test_extension_equals_deep_copy_reference(self, mock_system, base_dataset):
        # Given a reference result built the old way: deep copies for
        # every year, then _apply_uprating with its defensive copy.
        reference_years = [base_dataset.copy()]
        for year in range(BASE_YEAR + 1, END_YEAR_SHORT + 1):
            next_year = base_dataset.copy()
            next_year.time_period = str(year)
            reference_years.append(next_year)
        reference = _apply_uprating(
            USMultiYearDataset(datasets=reference_years),
            system=mock_system,
            copy=True,
        )

        # When extending via the shallow fast path
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then every table of every year is exactly equal
        assert result.years == reference.years
        for year in result.years:
            for name, result_df, reference_df in zip(
                result[year].table_names,
                result[year].tables,
                reference[year].tables,
            ):
                pd.testing.assert_frame_equal(
                    result_df,
                    reference_df,
                    check_exact=True,
                    obj=f"{name}/{year}",
                )

    def test_extension_leaves_caller_dataset_untouched(self, mock_system, base_dataset):
        # Given snapshots of the caller's frames
        snapshots = [df.copy() for df in base_dataset.tables]

        # When extending
        call_extend_with_mock_system(mock_system, base_dataset, end_year=END_YEAR_SHORT)

        # Then the caller's dataset is bit-identical
        for name, df, snapshot in zip(
            base_dataset.table_names, base_dataset.tables, snapshots
        ):
            pd.testing.assert_frame_equal(df, snapshot, check_exact=True, obj=name)

    def test_carried_forward_columns_share_base_year_buffers(
        self, mock_system, base_dataset
    ):
        # When extending
        result = call_extend_with_mock_system(
            mock_system, base_dataset, end_year=END_YEAR_SHORT
        )

        # Then carried-forward columns share memory with the base year —
        # this is the performance win; if this fails, deep copies crept
        # back into the extension path.
        assert np.shares_memory(
            result[BASE_YEAR + 1].person["age"].values,
            result[BASE_YEAR].person["age"].values,
        )

        # And uprated columns are freshly materialized per year.
        assert not np.shares_memory(
            result[BASE_YEAR + 1].person["employment_income"].values,
            result[BASE_YEAR].person["employment_income"].values,
        )

    def test_apply_uprating_default_still_copies(self, mock_system, base_dataset):
        # Given a multi-year dataset the caller owns
        next_year = base_dataset.copy()
        next_year.time_period = str(BASE_YEAR + 1)
        multi = USMultiYearDataset(datasets=[base_dataset.copy(), next_year])
        snapshot = multi[BASE_YEAR + 1].person["employment_income"].copy()

        # When uprating with the default copy=True
        _apply_uprating(multi, system=mock_system)

        # Then the caller's dataset is not modified in place
        assert (multi[BASE_YEAR + 1].person["employment_income"] == snapshot).all()

    def test_apply_uprating_copy_false_modifies_in_place(
        self, mock_system, base_dataset
    ):
        # Given a multi-year dataset built from private copies
        next_year = base_dataset.copy()
        next_year.time_period = str(BASE_YEAR + 1)
        multi = USMultiYearDataset(datasets=[base_dataset.copy(), next_year])

        # When uprating with copy=False (the extension fast path)
        result = _apply_uprating(multi, system=mock_system, copy=False)

        # Then the input dataset itself is uprated in place
        assert result is multi
        expected = EMPLOYMENT_INCOME_BASE * EMPLOYMENT_INCOME_GROWTH_FACTOR_2024_TO_2025
        np.testing.assert_allclose(
            multi[BASE_YEAR + 1].person["employment_income"].values, expected
        )


# ---------------------------------------------------------------------------
# Zero uprating index
# ---------------------------------------------------------------------------

POPULATION_UPRATING = "calibration.gov.census.populations.total"
SOI_SOCIAL_SECURITY = "calibration.gov.irs.soi.social_security"
BOUNDED_ZERO = {
    "2024-01-01": 100.0,
    "2025-01-01": 0.0,
    "2026-01-01": 110.0,
    "2027-01-01": 120.0,
}


def _extend_on_index(
    index, column="some_income", uprating="test.param", base=(100.0, -40.0)
):
    """Extend ``base`` in ``column`` through the last year of ``index``."""
    system = MockSystem(
        variables={column: MockVariable(column, uprating=uprating)},
        parameters=build_mock_parameters({uprating: index}),
    )
    dataset = USSingleYearDataset(
        person=pd.DataFrame({"person_id": [1, 2], column: list(base)}),
        household=pd.DataFrame({"household_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        time_period=BASE_YEAR,
    )
    end_year = max(int(period[:4]) for period in index)
    result = call_extend_with_mock_system(system, dataset, end_year=end_year)
    return {
        year: result.datasets[year].person[column].tolist() for year in result.years
    }


class TestZeroUpratingIndex:
    """No growth is defined from a zero index. While a zero that follows a
    nonzero year lasts, the columns stay at zero; when it ends they grow from
    the last year the index was nonzero, as core uprates a stored input from
    that input's own year. An index that is zero from the first year carries
    the stored values until it is nonzero."""

    @pytest.mark.parametrize(
        "column, uprating, base",
        [
            ("some_income", "test.param", (100.0, -40.0)),
            # Through the national total's per-capita sibling.
            ("social_security", SOI_SOCIAL_SECURITY, (100.0, -40.0)),
            # A weight, through MICRODATA_UPRATING_OVERRIDES.
            ("person_weight", POPULATION_UPRATING, (10.0, 20.0)),
        ],
    )
    def test_a_bounded_zero_recovers_from_the_last_nonzero_year(
        self, column, uprating, base
    ):
        values = _extend_on_index(BOUNDED_ZERO, column, uprating, base)
        assert values[2025] == [0.0, 0.0]
        assert values[2026] == pytest.approx([b * 1.1 for b in base], rel=1e-12)
        assert values[2027] == pytest.approx([b * 1.2 for b in base], rel=1e-12)

    def test_a_zero_after_growth_recovers_from_that_growth(self):
        values = _extend_on_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 0.0,
                "2028-01-01": 126.0,
            }
        )
        assert values[2025] == pytest.approx([105.0, -42.0], rel=1e-12)
        assert values[2026] == values[2027] == [0.0, 0.0]
        assert values[2028] == pytest.approx([126.0, -50.4], rel=1e-12)

    def test_an_open_ended_zero_stays_at_zero(self):
        values = _extend_on_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 0.0,
                "2026-01-01": 0.0,
                "2027-01-01": 0.0,
            }
        )
        assert values[2025] == values[2026] == values[2027] == [0.0, 0.0]

    def test_a_zero_from_the_base_year_carries_the_stored_values(self):
        values = _extend_on_index(
            {
                "2024-01-01": 0.0,
                "2025-01-01": 0.0,
                "2026-01-01": 50.0,
                "2027-01-01": 60.0,
            }
        )
        assert values[2025] == values[2026] == [100.0, -40.0]
        assert values[2027] == pytest.approx([120.0, -48.0], rel=1e-12)


# ---------------------------------------------------------------------------
# Default horizon
# ---------------------------------------------------------------------------

# The default horizon comes from CPI-U's shipped file. Rent uprates by CPI-U
# less food and energy (``MICRODATA_UPRATING_OVERRIDES``), so these tests
# drop rent's override and give their mock rent CPI-U itself, to see the
# replacement's values age it.
CPI_U_UPRATING = "gov.bls.cpi.cpi_u"


def _rent_on_its_own_uprating(monkeypatch):
    """Drop rent's override, so the mock rent uprates by its variable's own
    index."""
    from policyengine_us.data import economic_assumptions

    overrides = dict(economic_assumptions.MICRODATA_UPRATING_OVERRIDES)
    overrides.pop("rent", None)
    monkeypatch.setattr(economic_assumptions, "MICRODATA_UPRATING_OVERRIDES", overrides)


class TestDefaultHorizon:
    def test_an_in_memory_cpi_u_keeps_the_shipped_horizon(self, monkeypatch):
        """A reform can replace gov.bls.cpi.cpi_u with a Parameter that has
        no YAML file. The default horizon stays the shipped file's, and the
        replacement's values still age a variable uprated by CPI-U."""
        from policyengine_us.system import system as default_system

        _rent_on_its_own_uprating(monkeypatch)

        shipped = _get_default_end_year(default_system)
        cpi = {
            f"{year}-01-01": 100.0 * 1.05 ** (year - BASE_YEAR)
            for year in range(BASE_YEAR, 2041)
        }
        tree = ParameterNode(
            "", data={"gov": {"bls": {"cpi": {"cpi_u": {"values": cpi}}}}}
        )
        assert tree.gov.bls.cpi.cpi_u.file_path is None
        policy = SimpleNamespace(
            variables={"rent": MockVariable("rent", uprating=CPI_U_UPRATING)},
            parameters=tree,
        )

        result = call_extend_with_mock_system(policy, build_single_year_dataset())

        assert result.years == list(range(BASE_YEAR, shipped + 1))
        np.testing.assert_allclose(
            result.datasets[shipped].household["rent"].values,
            RENT_BASE * 1.05 ** (shipped - BASE_YEAR),
            rtol=1e-9,
        )


def _listed_tree(specs):
    """A real parameter tree from {dotted path: {period: value}}, so the
    extension can read an index past the years it stores. A national total
    gets a per-capita sibling with the same values, as in
    ``build_mock_parameters``."""
    from policyengine_us.tools.per_capita_uprating import (
        is_national_total_path,
        per_capita_path,
    )

    data = {}
    for path, values in specs.items():
        paths = [path]
        if is_national_total_path(path):
            paths.append(per_capita_path(path))
        for each in paths:
            node = data
            *parents, name = each.split(".")
            for part in parents:
                node = node.setdefault(part, {})
            node[name] = {"values": dict(values)}
    return ParameterNode("", data=data)


def _extend_on_listed_index(
    index,
    end_year,
    column="some_income",
    uprating="test.param",
    base=(100.0, -40.0),
):
    """Extend ``base`` in ``column`` through ``end_year`` on a real parameter
    holding ``index``; return the stored values by year."""
    system = SimpleNamespace(
        variables={column: MockVariable(column, uprating=uprating)},
        parameters=_listed_tree({uprating: index}),
    )
    dataset = USSingleYearDataset(
        person=pd.DataFrame({"person_id": [1, 2], column: list(base)}),
        household=pd.DataFrame({"household_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        time_period=BASE_YEAR,
    )
    result = call_extend_with_mock_system(system, dataset, end_year=end_year)
    return {
        year: result.datasets[year].person[column].tolist() for year in result.years
    }


class TestZeroInTheLastStoredYear:
    """Core uprates a year after the stored ones from the latest stored year
    and keeps the stored value where the index is zero there. So when an
    index is zero in the last year asked for and nonzero later, the
    extension stores through the first year it is nonzero again, aged from
    the last nonzero year, and core grows the years after it from there."""

    @pytest.mark.parametrize(
        "column, uprating, base",
        [
            ("some_income", "test.param", (100.0, -40.0)),
            # Through the national total's per-capita sibling.
            ("social_security", SOI_SOCIAL_SECURITY, (100.0, -40.0)),
            # A weight, through MICRODATA_UPRATING_OVERRIDES.
            ("person_weight", POPULATION_UPRATING, (10.0, 20.0)),
        ],
    )
    def test_a_zero_in_the_last_year_is_stored_through_its_end(
        self, column, uprating, base
    ):
        values = _extend_on_listed_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": 132.3,
            },
            end_year=2026,
            column=column,
            uprating=uprating,
            base=base,
        )
        assert list(values) == [2024, 2025, 2026, 2027]
        assert values[2026] == [0.0, 0.0]
        assert values[2027] == pytest.approx([b * 1.26 for b in base], rel=1e-12)

    def test_a_zero_over_the_last_years_is_stored_through_its_end(self):
        values = _extend_on_listed_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2028-01-01": 126.0,
            },
            end_year=2026,
        )
        assert list(values) == [2024, 2025, 2026, 2027, 2028]
        assert values[2026] == values[2027] == [0.0, 0.0]
        assert values[2028] == pytest.approx([126.0, -50.4], rel=1e-12)

    def test_a_zero_from_the_base_year_is_stored_through_its_end(self):
        """The stored values carry until the index is nonzero, as within the
        stored years; core grows the later years from that year."""
        values = _extend_on_listed_index(
            {"2024-01-01": 0.0, "2026-01-01": 50.0, "2027-01-01": 60.0},
            end_year=2025,
        )
        assert list(values) == [2024, 2025, 2026]
        assert values[2025] == values[2026] == [100.0, -40.0]

    def test_an_open_ended_zero_adds_no_years(self):
        values = _extend_on_listed_index(
            {"2024-01-01": 100.0, "2025-01-01": 105.0, "2026-01-01": 0.0},
            end_year=2026,
        )
        assert list(values) == [2024, 2025, 2026]
        assert values[2026] == [0.0, 0.0]

    def test_a_zero_that_reaches_an_undefined_value_adds_no_years(self):
        """Storing through the undefined year would raise, and core keeps
        the stored value there too."""
        values = _extend_on_listed_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": None,
                "2028-01-01": 126.0,
            },
            end_year=2026,
        )
        assert list(values) == [2024, 2025, 2026]

    def test_the_search_stops_ten_years_after_the_last_year(self):
        from policyengine_us.data.economic_assumptions import _MAX_YEARS_PAST_END

        assert _MAX_YEARS_PAST_END == 10

        def last_stored(recovery):
            index = {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                f"{recovery}-01-01": 126.0,
            }
            return max(_extend_on_listed_index(index, end_year=2026))

        assert last_stored(2036) == 2036
        assert last_stored(2037) == 2026

    def test_an_index_with_no_zero_adds_no_years(self):
        values = _extend_on_listed_index(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 121.0,
                "2027-01-01": 133.1,
            },
            end_year=2025,
        )
        assert list(values) == [2024, 2025]

    def test_an_added_year_keeps_structure_and_ages_all_stored_inputs(self):
        """A recovery year differs from a fully stored year only by formula
        columns. IDs and membership roles are structural even if a variable
        with the same name has a formula."""
        system = SimpleNamespace(
            variables={
                "some_income": MockVariable("some_income", uprating="test.param"),
                "other_income": MockVariable("other_income", uprating="test.other"),
                "computed_income": MockVariable(
                    "computed_income", uprating="test.formula", formula=True
                ),
                "person_id": MockVariable(
                    "person_id", uprating="test.other", formula=True
                ),
                "person_household_id": MockVariable("person_household_id"),
                "person_tax_unit_role": MockVariable(
                    "person_tax_unit_role", formula=True
                ),
                "household_id": MockVariable("household_id"),
            },
            parameters=_listed_tree(
                {
                    "test.param": {
                        "2024-01-01": 100.0,
                        "2025-01-01": 0.0,
                        "2026-01-01": 110.0,
                    },
                    "test.other": {
                        f"{year}-01-01": 100.0 * 1.1 ** (year - BASE_YEAR)
                        for year in range(BASE_YEAR, 2030)
                    },
                    "test.formula": {
                        "2024-01-01": 100.0,
                        "2026-01-01": None,
                    },
                }
            ),
        )
        dataset = USSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 1],
                    "person_tax_unit_role": ["member", "member"],
                    "role": ["member", "member"],
                    "some_income": [100.0, -40.0],
                    "other_income": [10.0, 20.0],
                    "computed_income": [5.0, 6.0],
                }
            ),
            household=pd.DataFrame({"household_id": [1], "household_note": [7.0]}),
            # Structural even when absent from the variable registry.
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )
        result = call_extend_with_mock_system(system, dataset, end_year=2025)
        assert result.years == [2024, 2025, 2026]
        assert list(result.datasets[2025].person.columns) == list(
            dataset.person.columns
        )
        added = result.datasets[2026]
        assert list(added.person.columns) == [
            column for column in dataset.person if column != "computed_income"
        ]
        pd.testing.assert_frame_equal(
            added.person.iloc[:, :4], dataset.person.iloc[:, :4]
        )
        assert added.person["some_income"].tolist() == pytest.approx(
            [110.0, -44.0], rel=1e-12
        )
        assert added.person["other_income"].tolist() == pytest.approx(
            [12.1, 24.2], rel=1e-12
        )
        for table, original in zip(added.tables[1:], dataset.tables[1:]):
            pd.testing.assert_frame_equal(table, original)

    def test_recovery_year_persists_with_person_id_as_only_person_column(
        self, tmp_path
    ):
        from policyengine_us.system import system as default_system

        debt = "household_other_real_estate_debt"
        system = SimpleNamespace(
            variables={
                name: default_system.variables[name] for name in ("person_id", debt)
            },
            parameters=_listed_tree(
                {
                    CPI_U_UPRATING: {
                        "2024-01-01": 100.0,
                        "2025-01-01": 105.0,
                        "2026-01-01": 0.0,
                        "2027-01-01": 110.0,
                    },
                }
            ),
        )
        dataset = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1]}),
            household=pd.DataFrame({"household_id": [1], debt: [100.0]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )
        result = call_extend_with_mock_system(system, dataset, end_year=2026)
        assert result[2027].household[debt].item() == pytest.approx(110.0)

        path = tmp_path / "recovery.h5"
        result.save(path)
        reloaded = USMultiYearDataset(file_path=path)
        assert reloaded.years == [2024, 2025, 2026, 2027]
        assert reloaded[2027].person.person_id.tolist() == [1]
        assert reloaded[2027].household[debt].item() == pytest.approx(110.0)

    @pytest.mark.parametrize("twin", [False, True])
    def test_an_added_year_stores_a_column_moved_onto_an_input(self, twin):
        """``Microsimulation`` moves a pre-response aggregate's stored value
        onto its pre-response input, and a Social Security component's onto
        its reported source, before it calculates, so their formulas still
        run on the stored value: those columns are stored in the added year.
        A component whose ``_reported`` twin the dataset also holds stays a
        final override of its formula, so it is not stored there, and the
        twin, an input, is. Only employment's index is recovering. Social
        Security and partnership income are aged on their own indices."""
        soi_employment = "calibration.gov.irs.soi.employment_income"
        soi_partnership = "calibration.gov.irs.soi.partnership_s_corp_income"
        recovering = {"2024-01-01": 100.0, "2025-01-01": 0.0, "2026-01-01": 110.0}
        variables = {
            name: MockVariable(name, uprating="test.param", formula=True)
            for name in (
                "employment_income",
                "social_security_retirement",
                "computed_income",
            )
        }
        variables["partnership_income"] = MockVariable("partnership_income")
        person = {
            "employment_income": [100.0, -40.0],
            "partnership_income": [10.0, 20.0],
            "social_security_retirement": [10.0, 20.0],
            "computed_income": [5.0, 6.0],
        }
        if twin:
            variables["social_security_retirement_reported"] = MockVariable(
                "social_security_retirement_reported", uprating=SOI_SOCIAL_SECURITY
            )
            person["social_security_retirement_reported"] = [1.0, 2.0]
        system = SimpleNamespace(
            variables=variables,
            parameters=_listed_tree(
                {
                    soi_employment: recovering,
                    SOI_SOCIAL_SECURITY: {
                        "2024-01-01": 100.0,
                        "2025-01-01": 120.0,
                        "2026-01-01": 130.0,
                    },
                    soi_partnership: {
                        "2024-01-01": 100.0,
                        "2025-01-01": 105.0,
                        "2026-01-01": 120.0,
                    },
                    "test.param": recovering,
                }
            ),
        )
        dataset = USSingleYearDataset(
            person=pd.DataFrame(person),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )
        result = call_extend_with_mock_system(system, dataset, end_year=2025)
        assert result.years == [2024, 2025, 2026]
        stored = result[2026].person
        if twin:
            social_security_column = "social_security_retirement_reported"
            expected_social_security = [1.3, 2.6]
        else:
            social_security_column = "social_security_retirement"
            expected_social_security = [13.0, 26.0]
        assert set(stored.columns) == {
            "employment_income",
            "partnership_income",
            social_security_column,
        }
        assert stored["employment_income"].tolist() == pytest.approx([110.0, -44.0])
        assert stored["partnership_income"].tolist() == pytest.approx([12.0, 24.0])
        assert stored[social_security_column].tolist() == pytest.approx(
            expected_social_security
        )


class TestDefaultHorizonFromTheShippedFile:
    def test_a_file_backed_cpi_u_keeps_the_shipped_horizon(self, tmp_path, monkeypatch):
        """A reform can replace gov.bls.cpi.cpi_u with a Parameter read from
        another YAML file, here one that ends in 2030. The default horizon
        stays the shipped file's, and the replacement's values still age a
        variable uprated by CPI-U, which holds its 2030 value after 2030."""
        import yaml
        from policyengine_core.parameters import Parameter

        from policyengine_us.system import system as default_system

        _rent_on_its_own_uprating(monkeypatch)

        shipped = _get_default_end_year(default_system)
        cpi = {
            f"{year}-01-01": 100.0 * 1.05 ** (year - BASE_YEAR)
            for year in range(BASE_YEAR, 2031)
        }
        path = tmp_path / "cpi_u.yaml"
        path.write_text(yaml.safe_dump({"values": cpi}))
        cpi_u = Parameter(CPI_U_UPRATING, {"values": cpi}, file_path=str(path))
        assert get_parameter_last_year(cpi_u) == 2030 < shipped
        policy = SimpleNamespace(
            variables={"rent": MockVariable("rent", uprating=CPI_U_UPRATING)},
            parameters=SimpleNamespace(
                gov=SimpleNamespace(
                    bls=SimpleNamespace(cpi=SimpleNamespace(cpi_u=cpi_u))
                )
            ),
        )

        result = call_extend_with_mock_system(policy, build_single_year_dataset())

        assert result.years == list(range(BASE_YEAR, shipped + 1))
        np.testing.assert_allclose(
            result.datasets[shipped].household["rent"].values,
            RENT_BASE * 1.05 ** (2030 - BASE_YEAR),
            rtol=1e-9,
        )


def _extend_on_two_indices(first, second, end_year):
    """Extend two columns, each on its own real parameter, through
    ``end_year``; return each column's stored values by year, for the years
    that store it."""
    system = SimpleNamespace(
        variables={
            "some_income": MockVariable("some_income", uprating="test.param"),
            "other_income": MockVariable("other_income", uprating="test.other"),
        },
        parameters=_listed_tree({"test.param": first, "test.other": second}),
    )
    dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "some_income": [100.0, -40.0],
                "other_income": [10.0, 20.0],
            }
        ),
        household=pd.DataFrame({"household_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        time_period=BASE_YEAR,
    )
    result = call_extend_with_mock_system(system, dataset, end_year=end_year)
    return {
        column: {
            year: result.datasets[year].person[column].tolist()
            for year in result.years
            if column in result.datasets[year].person
        }
        for column in ("some_income", "other_income")
    }


class TestEveryIndexInTheAddedYears:
    """The search rechecks every stored input's index in each recovery year.

    Each index's zero or undefined values affect storage on that index.
    """

    @pytest.mark.parametrize(
        "later",
        [
            {"2027-01-01": None},
            {"2027-01-01": 0.0, "2037-01-01": 150.0},
        ],
        ids=["undefined", "zero_recovers_after_bound"],
    )
    def test_unrelated_index_does_not_cancel_valid_recovery(self, later):
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 121.0,
                **later,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027]
        assert values["some_income"][2026] == [0.0, 0.0]
        assert values["some_income"][2027] == pytest.approx([126.0, -50.4], rel=1e-12)
        assert list(values["other_income"]) == [2024, 2025, 2026]
        assert values["other_income"][2026] == pytest.approx([12.1, 24.2], rel=1e-12)

    @pytest.mark.parametrize(
        "later, last_year, other_amounts",
        [
            (
                {"2027-01-01": 0.0, "2028-01-01": 146.41},
                2028,
                {2027: [0.0, 0.0], 2028: [14.641, 29.282]},
            ),
            ({"2027-01-01": 0.0}, 2027, {2027: [0.0, 0.0]}),
            ({"2027-01-01": None, "2028-01-01": 146.41}, 2027, {}),
            ({"2027-01-01": 0.0, "2040-01-01": 150.0}, 2027, {}),
            ({"2027-01-01": 0.0, "2037-01-01": 150.0}, 2027, {}),
        ],
        ids=[
            "zero_then_nonzero",
            "zero_for_good",
            "undefined",
            "zero_past_the_bound",
            "zero_ending_past_the_bound",
        ],
    )
    def test_an_index_can_start_at_zero_in_an_added_year(
        self, later, last_year, other_amounts
    ):
        """A zero starting in an added year also needs a nonzero anchor.

        A permanent zero can stay stored. If the second index is undefined
        or its zero continues past the bound, its storage ends before that
        year and the first index reaches its recovery.
        """
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 121.0,
                **later,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == list(range(2024, last_year + 1))
        assert list(values["other_income"]) == [2024, 2025, 2026, *other_amounts]
        assert values["some_income"][last_year] == pytest.approx(
            [126.0, -50.4], rel=1e-12
        )
        assert values["other_income"][2026] == pytest.approx([12.1, 24.2], rel=1e-12)
        for year, amounts in other_amounts.items():
            assert values["other_income"][year] == pytest.approx(amounts, rel=1e-12)

    def test_an_index_that_zeroes_again_is_stored_through_its_last_end(self):
        """The first index recovers, then is zero again in the year the
        second recovers; storage continues through the first recovers again."""
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": 0.0,
                "2029-01-01": 140.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 0.0,
                "2027-01-01": 0.0,
                "2028-01-01": 130.0,
                "2029-01-01": 140.0,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027, 2028, 2029]
        assert values["some_income"][2029] == pytest.approx([140.0, -56.0], rel=1e-12)
        assert values["other_income"][2029] == pytest.approx([14.0, 28.0], rel=1e-12)

    def test_an_undefined_index_in_an_added_year_preserves_prior_recovery(self):
        """Both indices are zero in the last year asked for. The first is
        undefined in the year the second recovers. Each column stores
        through its own recovery, and only the second is aged into 2028."""
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": None,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 0.0,
                "2028-01-01": 146.41,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027]
        assert values["some_income"][2027] == pytest.approx([126.0, -50.4], rel=1e-12)
        assert list(values["other_income"]) == [2024, 2025, 2026, 2027, 2028]
        assert values["other_income"][2027] == [0.0, 0.0]
        assert values["other_income"][2028] == pytest.approx(
            [14.641, 29.282], rel=1e-12
        )

    def test_a_zero_for_good_in_an_added_year_adds_no_year_past_it(self):
        """The first index recovers in an added year and is zero for good
        from the year the second recovers. Its column is zero in every later
        year whether or not those years are stored, so storage ends with the
        second index's recovery."""
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": 0.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 0.0,
                "2028-01-01": 146.41,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027, 2028]
        assert values["some_income"][2027] == pytest.approx([126.0, -50.4], rel=1e-12)
        assert values["some_income"][2028] == [0.0, 0.0]
        assert values["other_income"][2028] == pytest.approx(
            [14.641, 29.282], rel=1e-12
        )

    def test_a_zero_past_the_bound_in_an_added_year_ends_one_columns_storage(self):
        """The first index recovers in an added year and is zero again from
        the year the second recovers until more than ten years later. Keep
        the first column's nonzero anchor and store the second's recovery."""
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": 0.0,
                "2040-01-01": 150.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 0.0,
                "2028-01-01": 146.41,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027]
        assert values["some_income"][2027] == pytest.approx([126.0, -50.4], rel=1e-12)
        assert list(values["other_income"]) == [2024, 2025, 2026, 2027, 2028]
        assert values["other_income"][2028] == pytest.approx(
            [14.641, 29.282], rel=1e-12
        )

    def test_the_bound_does_not_move_when_another_index_recovers(self):
        """As above, but the first index's second zero ends within ten years
        of the year it starts and more than ten years after the last year
        asked for, so only the second column is aged into 2028."""
        values = _extend_on_two_indices(
            {
                "2024-01-01": 100.0,
                "2025-01-01": 105.0,
                "2026-01-01": 0.0,
                "2027-01-01": 126.0,
                "2028-01-01": 0.0,
                "2037-01-01": 150.0,
            },
            {
                "2024-01-01": 100.0,
                "2025-01-01": 110.0,
                "2026-01-01": 0.0,
                "2028-01-01": 146.41,
            },
            end_year=2026,
        )
        assert list(values["some_income"]) == [2024, 2025, 2026, 2027]
        assert values["some_income"][2027] == pytest.approx([126.0, -50.4], rel=1e-12)
        assert list(values["other_income"]) == [2024, 2025, 2026, 2027, 2028]
        assert values["other_income"][2028] == pytest.approx(
            [14.641, 29.282], rel=1e-12
        )

    def test_an_undefined_base_year_index_only_blocks_its_own_column(self):
        """The second input has no defined base-year index to age it from.
        The first input still reaches recovery and carries its base values
        because it has no earlier nonzero index."""
        values = _extend_on_two_indices(
            {"2024-01-01": 0.0, "2025-01-01": 105.0},
            {"2024-01-01": None, "2025-01-01": 110.0},
            end_year=2024,
        )
        assert list(values["some_income"]) == [2024, 2025]
        assert (
            values["some_income"][2024]
            == values["some_income"][2025]
            == [
                100.0,
                -40.0,
            ]
        )
        assert list(values["other_income"]) == [2024]

    def test_a_column_whose_index_cannot_be_resolved_is_left_to_aging(self):
        """The search skips a column whose national total lacks its
        per-capita series; aging that column raises with the reason."""
        from policyengine_core.parameters import ParameterNode

        total = "calibration.gov.cbo.income_by_source.adjusted_gross_income"
        system = SimpleNamespace(
            variables={"some_income": MockVariable("some_income", uprating=total)},
            parameters=ParameterNode(
                "",
                data={
                    "calibration": {
                        "gov": {
                            "cbo": {
                                "income_by_source": {
                                    "adjusted_gross_income": {
                                        "values": {"2024-01-01": 1.0}
                                    }
                                }
                            }
                        }
                    }
                },
            ),
        )
        dataset = USSingleYearDataset(
            person=pd.DataFrame({"person_id": [1], "some_income": [100.0]}),
            household=pd.DataFrame({"household_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            time_period=BASE_YEAR,
        )
        with pytest.raises(ValueError, match="per_capita is missing"):
            call_extend_with_mock_system(system, dataset, end_year=2025)
