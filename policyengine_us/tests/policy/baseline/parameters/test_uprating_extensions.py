"""Test unified uprating extensions through 2100."""

import math
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_us.system import system
from policyengine_us.parameters.uprating_extensions import (
    LONG_RUN_CBO_INCOME_BY_SOURCE_PARAMETERS,
    extend_educator_expense_cap,
    round_social_security_amount,
    round_social_security_payroll_cap,
)


PARAMETERS = system.parameters


def test_all_uprating_factors_extend_to_2100():
    """Test that all uprating factors extend through 2100 with consistent growth rates."""
    parameters = PARAMETERS

    # Define all uprating parameters to test with their specific periods
    uprating_params = [
        ("IRS", parameters.gov.irs.uprating, "-01-01"),
        ("SNAP", parameters.gov.usda.snap.uprating, "-10-01"),
        ("SSA", parameters.gov.ssa.uprating, "-01-01"),
        ("HHS", parameters.gov.hhs.uprating, "-01-01"),
        ("CPI-U", parameters.gov.bls.cpi.cpi_u, "-02-01"),
        ("Chained CPI-U", parameters.gov.bls.cpi.c_cpi_u, "-02-01"),
        ("CPI-W", parameters.gov.bls.cpi.cpi_w, "-02-01"),
    ]

    for name, param, date_suffix in uprating_params:
        # Test that values exist and are positive for future years
        test_years = [2035, 2050, 2075, 2100]
        values = []

        for year in test_years:
            value = param(f"{year}{date_suffix}")
            assert value > 0, f"No positive {name} uprating value for year {year}"
            values.append(value)

        # Test that values are monotonically increasing
        for i in range(1, len(values)):
            assert values[i] > values[i - 1], (
                f"{name} uprating should increase from {test_years[i - 1]} to {test_years[i]}"
            )

        # Test that growth is consistent in the extended period
        # Use years after the projection period ends
        year1, year2, year3 = 2040, 2041, 2042
        val1 = param(f"{year1}{date_suffix}")
        val2 = param(f"{year2}{date_suffix}")
        val3 = param(f"{year3}{date_suffix}")

        growth_rate_1 = val2 / val1
        growth_rate_2 = val3 / val2

        # Growth rates should be approximately equal (within 0.1%)
        assert abs(growth_rate_1 - growth_rate_2) < 0.001, (
            f"{name} growth rate should be consistent: {growth_rate_1:.5f} vs {growth_rate_2:.5f}"
        )


def test_cbo_income_by_source_anchors_extend_to_2100():
    """CBO income-source anchors should not flatten after the budget window."""
    income_by_source = PARAMETERS.calibration.gov.cbo.income_by_source

    for parameter_name in LONG_RUN_CBO_INCOME_BY_SOURCE_PARAMETERS:
        parameter = getattr(income_by_source, parameter_name)
        values = [parameter(f"{year}-01-01") for year in [2036, 2050, 2075, 2100]]

        for value in values:
            assert value > 0, f"{parameter_name} should stay positive"
        for previous, current in zip(values, values[1:]):
            assert current != previous, f"{parameter_name} should extend after 2036"


def test_gross_social_security_benefits_extend_to_2100():
    """Gross Social Security benefits should not flatten after the budget window."""
    social_security = PARAMETERS.calibration.gov.cbo.social_security

    assert social_security("2037-01-01") > social_security("2036-01-01")
    assert social_security("2100-01-01") > social_security("2036-01-01")


def test_soi_social_security_uses_gross_benefit_uprater():
    """Social Security benefit inputs should age with gross benefits."""
    soi_social_security = PARAMETERS.calibration.gov.irs.soi.social_security
    gross_social_security = PARAMETERS.calibration.gov.cbo.social_security

    assert (
        soi_social_security.metadata["uprating"]
        == "calibration.gov.cbo.social_security"
    )

    for year in [2037, 2050, 2075, 2100]:
        previous_year = year - 1
        soi_growth = soi_social_security(f"{year}-01-01") / soi_social_security(
            f"{previous_year}-01-01"
        )
        gross_growth = gross_social_security(f"{year}-01-01") / gross_social_security(
            f"{previous_year}-01-01"
        )

        assert soi_growth == pytest.approx(gross_growth)


def test_social_security_benefit_inputs_use_gross_benefit_uprater():
    """Reported Social Security benefit inputs should share the gross-benefit path."""
    for variable_name in [
        "social_security_retirement",
        "social_security_disability",
        "social_security_survivors",
        "social_security_dependents",
    ]:
        assert (
            system.variables[variable_name].uprating
            == "calibration.gov.irs.soi.social_security"
        )


def test_cms_moop_per_capita_extends_to_2100():
    """Health expense input upraters should not flatten after 2035."""
    parameter = PARAMETERS.calibration.gov.hhs.cms.moop_per_capita

    assert parameter("2036-01-01") > parameter("2035-01-01")
    assert parameter("2100-01-01") > parameter("2036-01-01")


def test_soi_income_upraters_extend_without_trustees_reform():
    """SOI income upraters should inherit baseline long-run CBO extensions."""
    soi = PARAMETERS.calibration.gov.irs.soi

    for parameter_name in [
        "employment_income",
        "self_employment_income",
        "qualified_dividend_income",
        "taxable_interest_income",
        "taxable_pension_income",
        "tax_exempt_pension_income",
        "social_security",
    ]:
        parameter = getattr(soi, parameter_name)
        assert parameter("2037-01-01") > parameter("2036-01-01")
        assert parameter("2100-01-01") > parameter("2036-01-01")


def test_retirement_distribution_inputs_use_pension_upraters():
    """Retirement account components should age with pension income, not AGI."""
    taxable_uprater = "calibration.gov.irs.soi.taxable_pension_income"
    tax_exempt_uprater = "calibration.gov.irs.soi.tax_exempt_pension_income"

    for variable_name in [
        "csrs_retirement_pay",
        "keogh_distributions",
        "military_retirement_pay",
        "military_retirement_pay_survivors",
        "pension_survivors",
        "retirement_benefits_from_ss_exempt_employment",
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_403b_distributions",
        "taxable_federal_pension_income",
        "taxable_public_pension_income",
        "taxable_sep_distributions",
        "taxable_private_pension_income",
    ]:
        assert system.variables[variable_name].uprating == taxable_uprater

    for variable_name in [
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_403b_distributions",
        "tax_exempt_public_pension_income",
        "tax_exempt_sep_distributions",
        "tax_exempt_private_pension_income",
    ]:
        assert system.variables[variable_name].uprating == tax_exempt_uprater


def test_float_dollar_inputs_have_long_run_upraters():
    """Every float USD input should have a resolvable non-flat 2100 uprater."""
    missing = []
    unresolvable = []
    flat = []

    for variable in system.variables.values():
        if not (
            variable.is_input_variable()
            and variable.value_type is float
            and variable.unit == "currency-USD"
        ):
            continue

        if variable.uprating is None:
            missing.append(variable.name)
            continue

        parameter = PARAMETERS
        try:
            for path_part in variable.uprating.split("."):
                parameter = getattr(parameter, path_part)
            value_2036 = float(parameter("2036-01-01"))
            value_2100 = float(parameter("2100-01-01"))
        except (AttributeError, TypeError, ValueError):
            unresolvable.append((variable.name, variable.uprating))
            continue

        if value_2036 == value_2100:
            flat.append((variable.name, variable.uprating))

    assert missing == []
    assert unresolvable == []
    assert flat == []


def test_ssa_nawi_and_payroll_cap_extend_to_2100():
    """Test that the SSA NAWI and payroll cap do not flatten after 2035."""
    parameters = PARAMETERS

    nawi = parameters.gov.ssa.nawi
    payroll_cap = parameters.gov.irs.payroll.social_security.cap

    test_years = [2035, 2050, 2075, 2100]
    nawi_values = [nawi(f"{year}-01-01") for year in test_years]
    cap_values = [payroll_cap(f"{year}-01-01") for year in test_years]

    for i in range(1, len(test_years)):
        assert nawi_values[i] > nawi_values[i - 1], (
            f"NAWI should increase from {test_years[i - 1]} to {test_years[i]}"
        )
        assert cap_values[i] > cap_values[i - 1], (
            f"Payroll cap should increase from {test_years[i - 1]} to {test_years[i]}"
        )

    for year in [2036, 2040, 2050, 2100]:
        current_cap = payroll_cap(f"{year - 1}-01-01")
        expected_cap = round_social_security_payroll_cap(
            current_cap * nawi(f"{year - 2}-01-01") / nawi(f"{year - 3}-01-01")
        )
        assert payroll_cap(f"{year}-01-01") == expected_cap


def test_social_security_payroll_cap_formula_matches_known_values():
    """Test known caps against the statutory NAWI-indexing formula."""
    parameters = PARAMETERS

    payroll_cap = parameters.gov.irs.payroll.social_security.cap
    nawi = parameters.gov.ssa.nawi

    expected_2025_cap = round_social_security_payroll_cap(
        payroll_cap("2024-01-01") * nawi("2023-01-01") / nawi("2022-01-01")
    )

    assert expected_2025_cap == payroll_cap("2025-01-01")

    expected_2026_cap = round_social_security_payroll_cap(
        payroll_cap("1994-01-01") * nawi("2024-01-01") / nawi("1992-01-01")
    )

    assert expected_2026_cap == 184_500
    assert expected_2026_cap == payroll_cap("2026-01-01")


def test_social_security_parameters_include_latest_official_2026_values():
    """Test announced 2026 SSA values before forecasts resume."""
    parameters = PARAMETERS

    assert parameters.gov.ssa.uprating("2025-01-01") == 308.729
    assert parameters.gov.ssa.uprating("2026-01-01") == 317.265
    assert parameters.gov.ssa.social_security.wage_base("2026-01-01") == 184_500
    assert parameters.gov.ssa.sga.non_blind("2026-01-01") == 1_690
    assert parameters.gov.ssa.sga.blind("2026-01-01") == 2_830
    assert (
        parameters.gov.ssa.social_security.quarters_of_coverage_threshold("2026-01-01")
        == 1_890
    )
    assert (
        parameters.gov.ssa.social_security.earnings_test.exempt_amount_under_fra(
            "2026-01-01"
        )
        == 24_480
    )
    assert (
        parameters.gov.ssa.social_security.earnings_test.exempt_amount_year_of_fra(
            "2026-01-01"
        )
        == 65_160
    )

    pia = parameters.gov.ssa.social_security.pia.formula_factors("2026-01-01")
    assert pia.thresholds[1] == 1_286
    assert pia.thresholds[2] == 7_749


def test_social_security_wage_indexed_parameters_follow_statutory_rounding():
    """Wage-indexed benefit parameters should use lagged NAWI and statutory rounding."""
    parameters = PARAMETERS
    nawi = parameters.gov.ssa.nawi
    social_security = parameters.gov.ssa.social_security

    for year in [2027, 2036, 2050, 2100]:
        date = f"{year}-01-01"
        prior_date = f"{year - 1}-01-01"
        determination_nawi = nawi(f"{year - 2}-01-01")

        assert social_security.wage_base(
            date
        ) == parameters.gov.irs.payroll.social_security.cap(date)

        expected_qc_threshold = max(
            social_security.quarters_of_coverage_threshold(prior_date),
            round_social_security_amount(
                250 * determination_nawi / nawi("1976-01-01"),
                10,
            ),
        )
        assert (
            social_security.quarters_of_coverage_threshold(date)
            == expected_qc_threshold
        )

        expected_under_fra = max(
            social_security.earnings_test.exempt_amount_under_fra(prior_date),
            12
            * round_social_security_amount(
                670 * determination_nawi / nawi("1992-01-01"),
                10,
            ),
        )
        assert (
            social_security.earnings_test.exempt_amount_under_fra(date)
            == expected_under_fra
        )

        expected_year_of_fra = max(
            social_security.earnings_test.exempt_amount_year_of_fra(prior_date),
            12
            * round_social_security_amount(
                2_500 * determination_nawi / nawi("2000-01-01"),
                10,
            ),
        )
        assert (
            social_security.earnings_test.exempt_amount_year_of_fra(date)
            == expected_year_of_fra
        )

        pia = social_security.pia.formula_factors(date)
        assert pia.thresholds[1] == round_social_security_amount(
            180 * determination_nawi / nawi("1977-01-01"),
            1,
        )
        assert pia.thresholds[2] == round_social_security_amount(
            1_085 * determination_nawi / nawi("1977-01-01"),
            1,
        )

        expected_non_blind_sga = max(
            parameters.gov.ssa.sga.non_blind(prior_date),
            round_social_security_amount(
                700 * determination_nawi / nawi("1998-01-01"),
                10,
            ),
        )
        assert parameters.gov.ssa.sga.non_blind(date) == expected_non_blind_sga

        expected_blind_sga = max(
            parameters.gov.ssa.sga.blind(prior_date),
            round_social_security_amount(
                930 * determination_nawi / nawi("1992-01-01"),
                10,
            ),
        )
        assert parameters.gov.ssa.sga.blind(date) == expected_blind_sga


def test_uprating_growth_rates_are_reasonable():
    """Test that all uprating growth rates are within reasonable bounds."""
    parameters = PARAMETERS

    # Annual growth rates should be between 0.5% and 5% for inflation measures
    min_annual_growth = 1.005
    max_annual_growth = 1.05

    # Test all uprating parameters
    uprating_params = [
        ("IRS", parameters.gov.irs.uprating, "-01-01"),
        ("SNAP", parameters.gov.usda.snap.uprating, "-10-01"),
        ("SSA", parameters.gov.ssa.uprating, "-01-01"),
        ("HHS", parameters.gov.hhs.uprating, "-01-01"),
        ("CPI-U", parameters.gov.bls.cpi.cpi_u, "-02-01"),
        ("Chained CPI-U", parameters.gov.bls.cpi.c_cpi_u, "-02-01"),
        ("CPI-W", parameters.gov.bls.cpi.cpi_w, "-02-01"),
    ]

    year1, year2 = 2050, 2051

    for name, param, date_suffix in uprating_params:
        value_year1 = param(f"{year1}{date_suffix}")
        value_year2 = param(f"{year2}{date_suffix}")
        growth_rate = value_year2 / value_year1

        assert min_annual_growth <= growth_rate <= max_annual_growth, (
            f"{name} growth rate {growth_rate:.4f} outside reasonable bounds [{min_annual_growth:.3f}, {max_annual_growth:.3f}]"
        )


def test_cpi_relationships():
    """Test that CPI indices maintain expected relationships."""
    parameters = PARAMETERS

    # Test a few years to ensure relationships are maintained
    test_years = [2040, 2060, 2080, 2100]

    for year in test_years:
        cpi_u = parameters.gov.bls.cpi.cpi_u(f"{year}-02-01")
        c_cpi_u = parameters.gov.bls.cpi.c_cpi_u(f"{year}-02-01")

        # Chained CPI-U typically grows slower than regular CPI-U
        # due to substitution effects, but not always
        # Just verify both exist and are positive
        assert cpi_u > 0, f"CPI-U should be positive in {year}"
        assert c_cpi_u > 0, f"Chained CPI-U should be positive in {year}"


def test_retirement_contribution_limits_include_latest_explicit_irs_values():
    """Retirement contribution parameters should reflect the latest published IRS anchors."""
    from policyengine_us import Microsimulation

    sim = Microsimulation()

    p2025 = sim.tax_benefit_system.parameters("2025-01-01")
    p2026 = sim.tax_benefit_system.parameters("2026-01-01")
    p2027 = sim.tax_benefit_system.parameters("2027-01-01")

    limits2025 = p2025.gov.irs.gross_income.retirement_contributions.limit
    limits2026 = p2026.gov.irs.gross_income.retirement_contributions.limit
    limits2027 = p2027.gov.irs.gross_income.retirement_contributions.limit

    assert limits2025["401k"] == 23_500
    assert limits2026["401k"] == 24_500
    assert limits2026.annual_additions == 72_000

    assert limits2027["401k"] >= limits2026["401k"]
    assert limits2027.annual_additions >= limits2026.annual_additions


def statutory_educator_expense_cap(year):
    """26 U.S.C. 62(d)(3): $250 plus its increase, to the nearest $50."""
    index = PARAMETERS.gov.irs.uprating
    cpi = PARAMETERS.gov.bls.cpi.cpi_u

    def annual_cpi(year):
        aug_dec = sum(cpi(f"{year - 1}-{m:02d}-01") for m in range(8, 13))
        jan_jul = sum(cpi(f"{year}-{m:02d}-01") for m in range(1, 8))
        return (aug_dec + jan_jul) / 12

    denominator = index("2017-01-01") * annual_cpi(2014) / annual_cpi(2016)
    increase = 250 * max(index(f"{year}-01-01") / denominator - 1, 0)
    lower = math.floor(increase / 50) * 50
    return 250 + (lower if increase - lower < 25 else lower + 50)


def encoded_educator_expense_caps():
    """The year: value pairs written in the educator expense cap YAML."""
    path = (
        Path(__file__).parents[4] / "parameters/gov/irs/ald/educator_expense/cap.yaml"
    )
    values = yaml.safe_load(path.read_text())["values"]
    return {int(str(date)[:4]): value for date, value in values.items()}


def test_irs_cola_reproduces_published_educator_expense_caps():
    """The 62(d)(3) computation matches every IRS-published cap, 2016-2026."""
    # Start the extension before the first indexed year so the formula
    # itself has to reproduce the published values.
    expense = ParameterNode(
        "educator_expense", data={"cap": {"values": {"2015-01-01": 250}}}
    )
    parameters = SimpleNamespace(
        gov=SimpleNamespace(
            bls=PARAMETERS.gov.bls,
            irs=SimpleNamespace(
                uprating=PARAMETERS.gov.irs.uprating,
                ald=SimpleNamespace(educator_expense=expense),
            ),
        )
    )
    extend_educator_expense_cap(parameters, 2026)
    encoded = encoded_educator_expense_caps()
    for year in range(2016, 2027):
        assert expense.cap(f"{year}-01-01") == encoded[year], year


def test_educator_expense_cap_encoded_values_take_precedence():
    """The published caps in the YAML survive the statutory extension."""
    cap = PARAMETERS.gov.irs.ald.educator_expense.cap
    for year, value in encoded_educator_expense_caps().items():
        assert cap(f"{year}-01-01") == value, year
    # The 2002 value covers 2002-2015, before 62(d)(3) indexing.
    for year in range(2002, 2016):
        assert cap(f"{year}-01-01") == 250, year


def test_educator_expense_cap_projections_follow_statute():
    """Projected caps come from the $250 base, not the rounded 2026 $350."""
    cap = PARAMETERS.gov.irs.ald.educator_expense.cap
    last_encoded_year = max(encoded_educator_expense_caps())
    previous = cap(f"{last_encoded_year}-01-01")
    for year in range(last_encoded_year + 1, 2101):
        value = cap(f"{year}-01-01")
        assert value == statutory_educator_expense_cap(year), year
        assert value % 50 == 0, year
        assert value >= previous, year
        previous = value
    assert cap("2150-01-01") == cap("2100-01-01")

    # The release index puts the unrounded increase at $124.09 in 2032,
    # just below the $125 threshold for the next $50 step.
    for year in range(2027, 2033):
        assert cap(f"{year}-01-01") == 350, year
    for year in range(2033, 2036):
        assert cap(f"{year}-01-01") == 400, year


def test_educator_expense_cap_extension_rounds_the_base_increase_to_nearest_50():
    """Preserve the last published value and round subsequent increases."""
    cpi = SimpleNamespace(
        cpi_u=Parameter("cpi_u", data={"2013-08-01": 100, "2015-08-01": 200})
    )
    index = Parameter(
        "uprating",
        data={
            "2017-01-01": 150,
            "2031-01-01": 102,
            "2032-01-01": 112.5,
            "2033-01-01": 126,
        },
    )
    educator_expense = ParameterNode(
        "educator_expense",
        data={"cap": {"values": {"2002-01-01": 250, "2030-01-01": 999}}},
    )
    parameters = SimpleNamespace(
        gov=SimpleNamespace(
            bls=SimpleNamespace(cpi=cpi),
            irs=SimpleNamespace(
                uprating=index,
                ald=SimpleNamespace(educator_expense=educator_expense),
            ),
        )
    )
    extend_educator_expense_cap(parameters, 2033)

    cap = educator_expense.cap
    assert cap("2029-01-01") == 250
    assert cap("2030-01-01") == 999
    # The adjusted base index is 100 × 150 / 200 = 75. Increases of
    # $90, $125 and $170 round to $100, $150 and $150 respectively.
    assert cap("2031-01-01") == 350
    assert cap("2032-01-01") == 400
    assert cap("2033-01-01") == 400
    assert cap("2040-01-01") == 400
