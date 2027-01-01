"""Each dollar input follows the series closest to what it measures: its own
national series, the income source it is part of, prices for consumption
expenses and debts, CMS per-capita out-of-pocket spending for health costs,
premiums per enrollee, or the prices that index them, for health insurance
premiums, and the statutory limit for capped contributions."""

from pathlib import Path

import pytest
from policyengine_core.parameters import read_uprating
from policyengine_core.parameters.operations.get_parameter import get_parameter

from policyengine_us.data.economic_assumptions import (
    MICRODATA_UPRATING_OVERRIDES,
    get_parameter_last_year,
)
from policyengine_us.system import system
from policyengine_us.tools.per_capita_uprating import (
    PER_CAPITA_FUNCTION,
    per_capita_path,
)

EMPLOYMENT = per_capita_path("calibration.gov.irs.soi.employment_income")
SELF_EMPLOYMENT = per_capita_path("calibration.gov.irs.soi.self_employment_income")
CAPITAL_GAINS = per_capita_path("calibration.gov.irs.soi.long_term_capital_gains")
SHORT_TERM_CAPITAL_GAINS = per_capita_path(
    "calibration.gov.irs.soi.short_term_capital_gains"
)
ALIMONY = per_capita_path("calibration.gov.irs.soi.alimony_income")
UNEMPLOYMENT = per_capita_path("calibration.gov.irs.soi.unemployment_compensation")
DEFAULT = per_capita_path("calibration.gov.cbo.income_by_source.adjusted_gross_income")
CMS = "calibration.gov.hhs.cms.moop_per_capita"
ESI = "calibration.gov.hhs.cms.esi_premium_per_enrollee"
DIRECT_PURCHASE = "calibration.gov.hhs.cms.direct_purchase_premium_per_enrollee"
CPI_U = "gov.bls.cpi.cpi_u"
CPI_U_LESS_FOOD_AND_ENERGY = "gov.bls.cpi.cpi_u_less_food_and_energy"
MEDICAL_CPI = "gov.bls.cpi.cpi_u_medical_care"
PART_B = "calibration.gov.hhs.cms.medicare_part_b_premium_per_enrollee"
COLA = "gov.ssa.uprating"
HSA_FAMILY_LIMIT = (
    "gov.irs.gross_income.health_savings_account_contributions.limit.family"
)

EXPECTED = {
    # Pay, and amounts set as a share of pay.
    "hourly_wage": EMPLOYMENT,
    "tip_income": EMPLOYMENT,
    "fsla_overtime_premium": EMPLOYMENT,
    "w2_wages_from_qualified_business": EMPLOYMENT,
    "sstb_w2_wages_from_qualified_business": EMPLOYMENT,
    "traditional_401k_contributions_desired": EMPLOYMENT,
    "roth_401k_contributions_desired": EMPLOYMENT,
    "traditional_403b_contributions_desired": EMPLOYMENT,
    "roth_403b_contributions_desired": EMPLOYMENT,
    "traditional_ira_contributions_desired": EMPLOYMENT,
    "roth_ira_contributions_desired": EMPLOYMENT,
    "military_basic_pay": EMPLOYMENT,
    "military_service_income": EMPLOYMENT,
    "state_or_federal_salary": EMPLOYMENT,
    "pa_philadelphia_wage_tax_taxable_wages": EMPLOYMENT,
    # Wage-replacement benefits.
    "workers_compensation": EMPLOYMENT,
    "disability_benefits": EMPLOYMENT,
    "tax_exempt_disability_benefits": EMPLOYMENT,
    "disability_benefits_before_minimum_retirement_age": EMPLOYMENT,
    "disability_benefits_from_federal_plan": EMPLOYMENT,
    "disability_benefits_from_state_or_local_plan": EMPLOYMENT,
    "disability_benefits_from_military_plan": EMPLOYMENT,
    "self_employed_pension_contributions_desired": SELF_EMPLOYMENT,
    "self_employment_income_without_material_participation": SELF_EMPLOYMENT,
    # Components of capital gains.
    "long_term_capital_gains_on_collectibles": CAPITAL_GAINS,
    "long_term_capital_loss_carryover": CAPITAL_GAINS,
    "own_long_term_capital_loss_carryover": CAPITAL_GAINS,
    "estate_or_trust_long_term_capital_loss_carryover": CAPITAL_GAINS,
    "own_short_term_capital_loss_carryover": SHORT_TERM_CAPITAL_GAINS,
    "estate_or_trust_short_term_capital_loss_carryover": SHORT_TERM_CAPITAL_GAINS,
    "collectibles_gain_or_loss": CAPITAL_GAINS,
    "section_1202_gain": CAPITAL_GAINS,
    "unrecaptured_section_1250_gain_before_losses": CAPITAL_GAINS,
    "unrecaptured_section_1250_gain": CAPITAL_GAINS,
    "non_sch_d_capital_gains": CAPITAL_GAINS,
    "schedule_d_capital_gain_distributions": CAPITAL_GAINS,
    "long_term_capital_gains_on_small_business_stock": CAPITAL_GAINS,
    "long_term_capital_gains_on_assets_eligible_for_vt_exclusion": CAPITAL_GAINS,
    "property_sales_net_capital_gain": CAPITAL_GAINS,
    "other_net_gain": CAPITAL_GAINS,
    # Own national series.
    "alimony_income": ALIMONY,
    "alimony_expense": ALIMONY,
    "unemployment_compensation": UNEMPLOYMENT,
    # Health costs paid out of pocket.
    "other_medical_expenses": CMS,
    "over_the_counter_health_expenses": CMS,
    # Premiums for employer plans: the employer's share, the employee's
    # pre-tax share, and the premiums people report, most of them paid by
    # people with employer coverage.
    "employer_sponsored_insurance_premiums": ESI,
    "pre_tax_health_insurance_premiums": ESI,
    "health_insurance_premiums_without_medicare_part_b": ESI,
    "other_health_insurance_premiums": ESI,
    # Premiums for plans bought directly.
    "health_insurance_premiums": DIRECT_PURCHASE,
    # The part of those premiums that an S corporation pays, plus any long-term
    # care insurance premiums it pays.
    "s_corp_shareholder_health_insurance_premiums": DIRECT_PURCHASE,
    # Long-term care insurance premiums, whose deductible limits follow
    # medical care prices.
    "long_term_health_insurance_premiums": MEDICAL_CPI,
    # Medicare Part B premiums.
    "medicare_part_b_premiums_reported": PART_B,
    # Contributions under a cap that 26 U.S.C. 223(g) indexes to chained
    # CPI-U.
    "health_savings_account_payroll_contributions": HSA_FAMILY_LIMIT,
    # Benefits adjusted by the Social Security cost-of-living index.
    "veterans_benefits": COLA,
    # Consumption expenses, and the interest on debts, follow prices. The
    # per-mortgage balance and origination-year inputs stay on the default:
    # the file's formulas are outside the selective coverage job. Expenses
    # that are neither food nor energy follow CPI-U less food and energy;
    # energy, transportation (which includes fuel), care and support costs
    # and debts follow all-items CPI-U.
    "pre_subsidy_rent": CPI_U_LESS_FOOD_AND_ENERGY,
    "pre_subsidy_care_expenses": CPI_U_LESS_FOOD_AND_ENERGY,
    "spm_unit_pre_subsidy_childcare_expenses": CPI_U_LESS_FOOD_AND_ENERGY,
    "after_school_expenses": CPI_U_LESS_FOOD_AND_ENERGY,
    "care_and_support_costs": CPI_U,
    "care_and_support_payments_from_tax_filer": CPI_U,
    "qualified_tuition_expenses": CPI_U_LESS_FOOD_AND_ENERGY,
    "k12_tuition_and_fees": CPI_U_LESS_FOOD_AND_ENERGY,
    "pre_subsidy_electricity_expense": CPI_U,
    "gas_expense": CPI_U,
    "metered_gas_expense": CPI_U,
    "bottled_gas_expense": CPI_U,
    "fuel_oil_expense": CPI_U,
    "coal_expense": CPI_U,
    "wood_expense": CPI_U,
    "other_heating_fuel_expense": CPI_U,
    "cooking_fuel_expense": CPI_U,
    "heating_cooling_expense": CPI_U,
    "heating_expense_person": CPI_U,
    "water_expense": CPI_U_LESS_FOOD_AND_ENERGY,
    "sewage_expense": CPI_U_LESS_FOOD_AND_ENERGY,
    "trash_expense": CPI_U_LESS_FOOD_AND_ENERGY,
    "phone_cost": CPI_U_LESS_FOOD_AND_ENERGY,
    "broadband_cost": CPI_U_LESS_FOOD_AND_ENERGY,
    "homeowners_insurance": CPI_U_LESS_FOOD_AND_ENERGY,
    "homeowners_association_fees": CPI_U_LESS_FOOD_AND_ENERGY,
    "pre_subsidy_transportation_expense": CPI_U,
    "home_mortgage_interest": CPI_U,
    "home_mortgage_points": CPI_U,
    "mortgage_insurance_premiums": CPI_U,
    "second_residence_mortgage_interest": CPI_U,
    "second_residence_mortgage_points": CPI_U,
    "second_residence_mortgage_insurance_premiums": CPI_U,
    "student_loan_interest": CPI_U,
    "investment_interest_expense": CPI_U,
    # Still on the default.
    "charitable_cash_donations": DEFAULT,
    "miscellaneous_income": DEFAULT,
}


def _value(path, year):
    return get_parameter(system.parameters, path)(f"{year}-01-01")


@pytest.mark.parametrize("variable, series", sorted(EXPECTED.items()))
def test_variable_follows_expected_series(variable, series):
    assert system.variables[variable].uprating == series


@pytest.mark.parametrize("series", sorted(set(EXPECTED.values())))
def test_series_is_defined_across_the_projection_window(series):
    for year in (2024, 2025, 2030, 2035):
        assert _value(series, year) not in (None, 0)


def test_default_series_has_a_value_for_every_year():
    """A year with no value holds the previous one, so the per-capita index
    drifts down with population and then jumps when values resume. CBO AGI
    once held a tax-year 2013 total for 2015 and had nothing for 2016 to
    2018. Inputs on the default series dated 2018 came out 29% too high by
    2019, and Medicare IRMAA's lookback, which deflates income by the same
    index, put a household entered for 2019 alone at 0.765 of its income
    instead of 0.932. With the right 2015 total, the gap alone gives 14% and
    0.864."""
    total = get_parameter(system.parameters, _authored_series(DEFAULT))
    years = sorted(
        {
            int(value.instant_str[:4])
            for value in total.values_list
            if value.instant_str.endswith("-01-01")
        }
    )
    assert years == list(range(years[0], years[-1] + 1))


@pytest.mark.parametrize("year", (2025, 2030, 2035, 2036))
def test_unemployment_compensation_grows_with_cbo_unemployment_outlays(year):
    soi = "calibration.gov.irs.soi.unemployment_compensation"
    cbo = "calibration.gov.cbo.unemployment_compensation"
    assert _value(soi, year) / _value(soi, 2024) == pytest.approx(
        _value(cbo, year) / _value(cbo, 2024), rel=1e-12
    )


def test_unemployment_compensation_series_do_not_flatten_after_2036():
    for path in (
        "calibration.gov.cbo.unemployment_compensation",
        "calibration.gov.irs.soi.unemployment_compensation",
    ):
        assert _value(path, 2100) > _value(path, 2037) > _value(path, 2036)


def test_alimony_series_is_labelled_as_alimony():
    parameter = get_parameter(
        system.parameters, "calibration.gov.irs.soi.alimony_income"
    )
    assert parameter.metadata["label"] == "SOI alimony income"


def test_rent_override_matches_the_rent_input():
    assert MICRODATA_UPRATING_OVERRIDES["rent"] == CPI_U_LESS_FOOD_AND_ENERGY
    assert system.variables["pre_subsidy_rent"].uprating == CPI_U_LESS_FOOD_AND_ENERGY


METHODOLOGY_PAGE = (
    Path(__file__).parents[3] / "docs-quarto" / "methodology" / "spm-poverty.qmd"
)
PARAMETERS_FOLDER = "policyengine_us/parameters/"


def _authored_series(uprating):
    """The authored parameter behind an uprating path: for a series per
    person, the national total it divides."""
    parameter = get_parameter(system.parameters, uprating)
    calculated = parameter.metadata.get("calculated") or {}
    if calculated.get("function") == PER_CAPITA_FUNCTION:
        return calculated["inputs"][0]
    return uprating


def _series_that_inputs_follow():
    return sorted(
        {
            _authored_series(variable.uprating)
            for variable in system.variables.values()
            if getattr(variable, "uprating", None)
        }
    )


@pytest.mark.parametrize("series", _series_that_inputs_follow())
def test_methodology_page_links_every_series_an_input_follows(series):
    """The SPM methodology page names the series each family of inputs follows
    and sends every other uprated input to the default. That stays true only
    while the page links every series some input follows: the parameter's own
    file, the file that holds it, or the folder that holds it."""
    if not METHODOLOGY_PAGE.exists():
        pytest.skip("The documentation is not part of an installed package.")
    page = METHODOLOGY_PAGE.read_text()
    path = series.replace(".", "/")
    holder = path.rpartition("/")[0]
    links = (
        f"{PARAMETERS_FOLDER}{path}.yaml",
        f"{PARAMETERS_FOLDER}{holder}.yaml",
        f"{PARAMETERS_FOLDER}{holder})",
    )
    assert any(link in page for link in links), (
        f"{METHODOLOGY_PAGE.name} does not link {series}, which uprates at "
        "least one input. Say on the page which inputs follow it."
    )


def _january_years(parameter):
    return sorted(
        {
            int(value.instant_str[:4])
            for value in parameter.values_list
            if value.instant_str.endswith("-01-01")
        }
    )


@pytest.mark.parametrize("series", _series_that_inputs_follow())
def test_series_has_a_january_value_for_every_year(series):
    """A year with no value holds the previous one. The per-capita index then
    drifts down with population across the gap and jumps when values resume,
    and an input dated in or before the gap is uprated past it by the wrong
    factor. The IRS SOI series once had nothing between 2015 and 2020 or
    2021."""
    years = _january_years(get_parameter(system.parameters, series))
    missing = sorted(set(range(years[0], years[-1] + 1)) - set(years))
    assert missing == [], f"{series} has no January 1 value for {missing}"


@pytest.mark.parametrize("series", _series_that_inputs_follow())
def test_series_keeps_one_sign(series):
    """An uprating factor is a ratio of the series, so a series that crossed
    zero would turn every input projected across it from an income into a
    loss. Farm income is a net loss in every year; short-term capital gains
    held negative placeholders until it took SOI's net short-term capital
    gain."""
    parameter = get_parameter(system.parameters, series)
    years = _january_years(parameter)
    signs = {
        (value > 0) - (value < 0)
        for year in range(years[0], years[-1] + 1)
        if (value := parameter(f"{year}-01-01")) is not None
    }
    assert len(signs) == 1 and 0 not in signs, f"{series}: signs {sorted(signs)}"


SOI_SERIES_UPRATED_BY_CBO = sorted(
    series
    for series in _series_that_inputs_follow()
    if series.startswith("calibration.gov.irs.soi.")
    and get_parameter(system.parameters, series).metadata.get("uprating")
)


@pytest.mark.parametrize("series", SOI_SERIES_UPRATED_BY_CBO)
def test_soi_series_follows_its_projection_from_its_last_authored_year(series):
    """From its last authored value on, an SOI series grows with the series
    in its uprating metadata, so values filled in before that year cannot
    move the projection's growth."""
    total = get_parameter(system.parameters, series)
    uprating = total.metadata["uprating"]
    uprater = get_parameter(
        system.parameters,
        read_uprating(uprating, parameter=total).rule.index.parameter,
    )
    last = get_parameter_last_year(total)
    for year in range(last + 1, 2036):
        assert total(f"{year}-01-01") / total(f"{last}-01-01") == pytest.approx(
            uprater(f"{year}-01-01") / uprater(f"{last}-01-01"), rel=1e-12
        )


@pytest.mark.parametrize(
    "instant, expected",
    [
        # BLS series CUUR0000SA0L1E, not seasonally adjusted.
        ("1957-01-01", 28.5),
        ("2024-01-01", 313.623),
        ("2026-10-01", 339.921),
        # October 2025 was not published; September 2025 carries forward.
        ("2025-10-15", 330.804),
        # CBO's February 2026 calendar-year averages, CPI-U excluding food
        # and energy.
        ("2027-02-01", 347.626),
        ("2036-02-01", 425.698),
    ],
)
def test_cpi_u_less_food_and_energy_values(instant, expected):
    parameter = get_parameter(system.parameters, CPI_U_LESS_FOOD_AND_ENERGY)
    assert parameter(instant) == pytest.approx(expected, abs=1e-9)


def test_cpi_u_less_food_and_energy_grows_at_cbo_final_rate_after_2036():
    """After CBO's last projected year the series repeats CBO's 2035-2036
    growth, 425.698 / 416.255, as CPI-U does."""
    parameter = get_parameter(system.parameters, CPI_U_LESS_FOOD_AND_ENERGY)
    growth = 425.698 / 416.255
    assert parameter("2037-02-01") == pytest.approx(425.698 * growth, rel=1e-9)
    assert parameter("2100-02-01") == pytest.approx(425.698 * growth**64, rel=1e-9)
