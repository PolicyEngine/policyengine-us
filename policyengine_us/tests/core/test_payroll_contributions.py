import pytest
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.system import system as SYSTEM

PERIOD = "2026"
WAGES = 100_000


def make_simulation(
    state_code: str,
    *,
    county: str | None = None,
    employment_income: float = WAGES,
    health_savings_account_payroll_contributions: float = 0,
    employer_headcount: int = 100,
    employer_quarterly_payroll_expense_override: float = -1,
    pre_tax_health_insurance_premiums: float = 0,
    tip_income: float = 0,
    traditional_401k_contributions: float = 0,
    spm: dict | None = None,
) -> Simulation:
    household = {
        "members": ["person"],
        "state_code": {PERIOD: state_code},
    }
    if county is not None:
        household["county"] = {PERIOD: county}

    return Simulation(
        tax_benefit_system=SYSTEM,
        spm=spm,
        situation={
            "people": {
                "person": {
                    "age": {PERIOD: 30},
                    "employment_income": {PERIOD: employment_income},
                    "health_savings_account_payroll_contributions": {
                        PERIOD: health_savings_account_payroll_contributions
                    },
                    "employer_headcount": {PERIOD: employer_headcount},
                    "employer_quarterly_payroll_expense_override": {
                        PERIOD: employer_quarterly_payroll_expense_override
                    },
                    "pre_tax_health_insurance_premiums": {
                        PERIOD: pre_tax_health_insurance_premiums
                    },
                    "tip_income": {PERIOD: tip_income},
                    "traditional_401k_contributions_desired": {
                        PERIOD: traditional_401k_contributions
                    },
                }
            },
            "households": {"household": household},
            "tax_units": {"tax_unit": {"members": ["person"]}},
            "spm_units": {"spm_unit": {"members": ["person"]}},
            "families": {"family": {"members": ["person"]}},
            "marital_units": {"marital_unit": {"members": ["person"]}},
        },
    )


def calculate(sim: Simulation, variable: str) -> float:
    return sim.calculate(variable, PERIOD)[0]


@pytest.mark.parametrize(
    ("state_code", "variable", "expected"),
    [
        pytest.param("CO", "employer_total_co_famli_taxable_wages", 4_000, id="CO"),
        pytest.param(
            "DC", "employer_total_dc_paid_leave_taxable_wages", 5_000, id="DC"
        ),
        pytest.param(
            "MA", "employer_total_ma_paid_leave_taxable_wages", 4_000, id="MA"
        ),
        pytest.param(
            "ME", "employer_total_me_paid_leave_taxable_wages", 4_000, id="ME"
        ),
        pytest.param(
            "MN", "employer_total_mn_paid_leave_taxable_wages", 4_000, id="MN"
        ),
        pytest.param(
            "OR", "employer_total_or_paid_leave_taxable_wages", 4_000, id="OR"
        ),
        pytest.param(
            "VT", "employer_total_vt_child_care_contribution_wages", 5_000, id="VT"
        ),
        pytest.param(
            "WA", "employer_total_wa_paid_leave_taxable_wages", 4_000, id="WA"
        ),
    ],
)
def test_employer_total_program_wage_base_defaults(
    state_code: str, variable: str, expected: float
):
    sim = Simulation(
        tax_benefit_system=SYSTEM,
        situation={
            "people": {
                "person": {
                    "age": {PERIOD: 30},
                    "employer_total_payroll_tax_gross_wages": {PERIOD: 5_000},
                    "employer_total_taxable_earnings_for_social_security": {
                        PERIOD: 4_000
                    },
                }
            },
            "households": {
                "household": {
                    "members": ["person"],
                    "state_code": {PERIOD: state_code},
                }
            },
            "tax_units": {"tax_unit": {"members": ["person"]}},
            "spm_units": {"spm_unit": {"members": ["person"]}},
            "families": {"family": {"members": ["person"]}},
            "marital_units": {"marital_unit": {"members": ["person"]}},
        },
    )

    assert calculate(sim, variable) == pytest.approx(expected)


def make_employer_total_simulation(
    state_code: str,
    *,
    employer_headcount: int = 100,
    employer_state_unemployment_tax_rate_override: float = -1,
    employer_total_payroll_tax_gross_wages: float = WAGES,
    employer_total_taxable_earnings_for_social_security: float = WAGES,
    employer_total_co_famli_taxable_wages: float = WAGES,
    employer_total_dc_paid_leave_taxable_wages: float = WAGES,
    employer_total_ma_paid_leave_taxable_wages: float = WAGES,
    employer_total_me_paid_leave_taxable_wages: float = WAGES,
    employer_total_mn_paid_leave_taxable_wages: float = WAGES,
    employer_total_or_paid_leave_taxable_wages: float = WAGES,
    employer_total_vt_child_care_contribution_wages: float = WAGES,
    employer_total_wa_paid_leave_taxable_wages: float = WAGES,
    employer_total_taxable_earnings_for_federal_unemployment_tax: float = 7_000,
    employer_total_taxable_earnings_for_state_unemployment_tax: float = 9_000,
    employer_ny_mctmt_zone_1_quarterly_payroll_expense: float = 0,
    employer_ny_mctmt_zone_2_quarterly_payroll_expense: float = 0,
    employer_total_co_denver_occupational_privilege_tax_employee_months: int = 0,
    employer_total_co_denver_occupational_privilege_tax_owner_months: int = 0,
    employer_total_co_glendale_occupational_privilege_tax_employee_months: int = 0,
    employer_total_co_glendale_occupational_privilege_tax_owner_months: int = 0,
    employer_total_co_greenwood_village_occupational_privilege_tax_employee_months: int = 0,
    employer_total_co_greenwood_village_occupational_privilege_tax_owner_months: int = 0,
    employer_total_co_sheridan_occupational_privilege_tax_employee_months: int = 0,
    employer_total_mo_st_louis_payroll_expense: float = 0,
    employer_total_or_trimet_taxable_wages: float = 0,
    employer_total_or_lane_transit_district_taxable_wages: float = 0,
    employer_total_wa_seattle_social_housing_excess_compensation: float = 0,
    employer_total_wa_seattle_payroll_expense_prior_year_total: float = 0,
    employer_total_wa_seattle_payroll_expense_current_year_total: float = 0,
    employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll: float = 0,
    employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll: float = 0,
) -> Simulation:
    return Simulation(
        tax_benefit_system=SYSTEM,
        situation={
            "people": {
                "person": {
                    "age": {PERIOD: 30},
                    "employer_headcount": {PERIOD: employer_headcount},
                    "employer_state_unemployment_tax_rate_override": {
                        PERIOD: employer_state_unemployment_tax_rate_override
                    },
                    "employer_total_payroll_tax_gross_wages": {
                        PERIOD: employer_total_payroll_tax_gross_wages
                    },
                    "employer_total_taxable_earnings_for_social_security": {
                        PERIOD: employer_total_taxable_earnings_for_social_security
                    },
                    "employer_total_co_famli_taxable_wages": {
                        PERIOD: employer_total_co_famli_taxable_wages
                    },
                    "employer_total_dc_paid_leave_taxable_wages": {
                        PERIOD: employer_total_dc_paid_leave_taxable_wages
                    },
                    "employer_total_ma_paid_leave_taxable_wages": {
                        PERIOD: employer_total_ma_paid_leave_taxable_wages
                    },
                    "employer_total_me_paid_leave_taxable_wages": {
                        PERIOD: employer_total_me_paid_leave_taxable_wages
                    },
                    "employer_total_mn_paid_leave_taxable_wages": {
                        PERIOD: employer_total_mn_paid_leave_taxable_wages
                    },
                    "employer_total_or_paid_leave_taxable_wages": {
                        PERIOD: employer_total_or_paid_leave_taxable_wages
                    },
                    "employer_total_vt_child_care_contribution_wages": {
                        PERIOD: employer_total_vt_child_care_contribution_wages
                    },
                    "employer_total_wa_paid_leave_taxable_wages": {
                        PERIOD: employer_total_wa_paid_leave_taxable_wages
                    },
                    "employer_total_taxable_earnings_for_federal_unemployment_tax": {
                        PERIOD: employer_total_taxable_earnings_for_federal_unemployment_tax
                    },
                    "employer_total_taxable_earnings_for_state_unemployment_tax": {
                        PERIOD: employer_total_taxable_earnings_for_state_unemployment_tax
                    },
                    "employer_ny_mctmt_zone_1_quarterly_payroll_expense": {
                        PERIOD: employer_ny_mctmt_zone_1_quarterly_payroll_expense
                    },
                    "employer_ny_mctmt_zone_2_quarterly_payroll_expense": {
                        PERIOD: employer_ny_mctmt_zone_2_quarterly_payroll_expense
                    },
                    "employer_total_co_denver_occupational_privilege_tax_employee_months": {
                        PERIOD: employer_total_co_denver_occupational_privilege_tax_employee_months
                    },
                    "employer_total_co_denver_occupational_privilege_tax_owner_months": {
                        PERIOD: employer_total_co_denver_occupational_privilege_tax_owner_months
                    },
                    "employer_total_co_glendale_occupational_privilege_tax_employee_months": {
                        PERIOD: employer_total_co_glendale_occupational_privilege_tax_employee_months
                    },
                    "employer_total_co_glendale_occupational_privilege_tax_owner_months": {
                        PERIOD: employer_total_co_glendale_occupational_privilege_tax_owner_months
                    },
                    "employer_total_co_greenwood_village_occupational_privilege_tax_employee_months": {
                        PERIOD: employer_total_co_greenwood_village_occupational_privilege_tax_employee_months
                    },
                    "employer_total_co_greenwood_village_occupational_privilege_tax_owner_months": {
                        PERIOD: employer_total_co_greenwood_village_occupational_privilege_tax_owner_months
                    },
                    "employer_total_co_sheridan_occupational_privilege_tax_employee_months": {
                        PERIOD: employer_total_co_sheridan_occupational_privilege_tax_employee_months
                    },
                    "employer_total_mo_st_louis_payroll_expense": {
                        PERIOD: employer_total_mo_st_louis_payroll_expense
                    },
                    "employer_total_or_trimet_taxable_wages": {
                        PERIOD: employer_total_or_trimet_taxable_wages
                    },
                    "employer_total_or_lane_transit_district_taxable_wages": {
                        PERIOD: employer_total_or_lane_transit_district_taxable_wages
                    },
                    "employer_total_wa_seattle_social_housing_excess_compensation": {
                        PERIOD: employer_total_wa_seattle_social_housing_excess_compensation
                    },
                    "employer_total_wa_seattle_payroll_expense_prior_year_total": {
                        PERIOD: employer_total_wa_seattle_payroll_expense_prior_year_total
                    },
                    "employer_total_wa_seattle_payroll_expense_current_year_total": {
                        PERIOD: employer_total_wa_seattle_payroll_expense_current_year_total
                    },
                    "employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll": {
                        PERIOD: employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll
                    },
                    "employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll": {
                        PERIOD: employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll
                    },
                }
            },
            "households": {
                "household": {
                    "members": ["person"],
                    "state_code": {PERIOD: state_code},
                }
            },
            "tax_units": {"tax_unit": {"members": ["person"]}},
            "spm_units": {"spm_unit": {"members": ["person"]}},
            "families": {"family": {"members": ["person"]}},
            "marital_units": {"marital_unit": {"members": ["person"]}},
        },
    )


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param(
            "CA",
            {
                "ca_employee_state_disability_insurance_contribution": 1_300,
                "ca_employee_state_payroll_tax": 1_300,
                "employee_state_payroll_tax": 1_300,
            },
            id="CA",
        ),
        pytest.param(
            "CO",
            {
                "co_employee_famli_contribution": 440,
                "co_employee_state_payroll_tax": 440,
                "employee_state_payroll_tax": 440,
            },
            id="CO",
        ),
        pytest.param(
            "CT",
            {
                "ct_employee_paid_leave_contribution": 500,
                "ct_employee_state_payroll_tax": 500,
                "employee_state_payroll_tax": 500,
            },
            id="CT",
        ),
        pytest.param(
            "DE",
            {
                "de_employee_paid_leave_contribution": 400,
                "de_employee_state_payroll_tax": 400,
                "employee_state_payroll_tax": 400,
            },
            id="DE",
        ),
        pytest.param(
            "HI",
            {
                "hi_employee_temporary_disability_insurance_contribution": 390.2262,
                "hi_employee_state_payroll_tax": 390.2262,
                "employee_state_payroll_tax": 390.2262,
            },
            id="HI",
        ),
        pytest.param(
            "MA",
            {
                "ma_employee_paid_leave_contribution": 460,
                "ma_employee_state_payroll_tax": 460,
                "employee_state_payroll_tax": 460,
            },
            id="MA",
        ),
        pytest.param(
            "ME",
            {
                "me_employee_paid_leave_contribution": 500,
                "me_employee_state_payroll_tax": 500,
                "employee_state_payroll_tax": 500,
            },
            id="ME",
        ),
        pytest.param(
            "MN",
            {
                "mn_employee_paid_leave_contribution": 440,
                "mn_employee_state_payroll_tax": 440,
                "employee_state_payroll_tax": 440,
            },
            id="MN",
        ),
        pytest.param(
            "NJ",
            {
                "nj_employee_temporary_disability_insurance_contribution": 190,
                "nj_employee_family_leave_insurance_contribution": 230,
                "nj_employee_unemployment_insurance_contribution": 171.36,
                "nj_employee_workforce_fund_contribution": 19.04,
                "nj_employee_state_payroll_tax": 610.40,
                "employee_state_payroll_tax": 610.40,
            },
            id="NJ",
        ),
        pytest.param(
            "NY",
            {
                "ny_employee_paid_family_leave_contribution": 411.91,
                "ny_employee_disability_benefits_contribution": 31.2,
                "ny_employee_state_payroll_tax": 443.11,
                "employee_state_payroll_tax": 443.11,
            },
            id="NY",
        ),
        pytest.param(
            "OR",
            {
                "or_employee_paid_leave_contribution": 600,
                "or_employee_statewide_transit_tax": 100,
                "or_employee_state_payroll_tax": 700,
                "employee_state_payroll_tax": 700,
            },
            id="OR",
        ),
        pytest.param(
            "PA",
            {
                "pa_employee_unemployment_compensation_contribution": 70,
                "pa_employee_state_payroll_tax": 70,
                "employee_state_payroll_tax": 70,
            },
            id="PA",
        ),
        pytest.param(
            "RI",
            {
                "ri_employee_temporary_disability_insurance_contribution": 1_100,
                "ri_employee_state_payroll_tax": 1_100,
                "employee_state_payroll_tax": 1_100,
            },
            id="RI",
        ),
        pytest.param(
            "VT",
            {
                "vt_employee_child_care_contribution": 110,
                "vt_employee_state_payroll_tax": 110,
                "employee_state_payroll_tax": 110,
            },
            id="VT",
        ),
        pytest.param(
            "WA",
            {
                "wa_employee_paid_leave_contribution": 807.159,
                "wa_employee_long_term_care_contribution": 580,
                "wa_employee_state_payroll_tax": 1_387.159,
                "employee_state_payroll_tax": 1_387.159,
            },
            id="WA",
        ),
    ],
)
def test_employee_state_payroll_contributions(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(state_code)

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount, abs=0.01)

    employee_payroll_components = sum(
        calculate(sim, variable)
        for variable in (
            "employee_social_security_tax",
            "employee_medicare_tax",
            "additional_medicare_tax",
            "employee_state_payroll_tax",
        )
    )
    assert calculate(sim, "employee_payroll_tax") == pytest.approx(
        employee_payroll_components
    )


def test_employee_payroll_tax_zero_when_payroll_tax_abolished():
    reform = Reform.from_dict(
        {
            "gov.contrib.ubi_center.flat_tax.abolish_payroll_tax": {
                "2026-01-01.2026-12-31": True,
            }
        },
        country_id="us",
    )
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(reform=(reform,)),
        situation={
            "people": {
                "person": {
                    "age": {PERIOD: 30},
                    "employment_income": {PERIOD: WAGES},
                }
            },
            "households": {
                "household": {
                    "members": ["person"],
                    "state_code": {PERIOD: "CA"},
                }
            },
            "tax_units": {"tax_unit": {"members": ["person"]}},
            "spm_units": {"spm_unit": {"members": ["person"]}},
            "families": {"family": {"members": ["person"]}},
            "marital_units": {"marital_unit": {"members": ["person"]}},
        },
    )

    assert calculate(sim, "employee_payroll_tax") == 0


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param(
            "CA",
            {
                "ca_employer_employment_training_tax": 7,
                "ca_employer_additional_state_payroll_tax": 7,
            },
            id="CA",
        ),
        pytest.param(
            "CO",
            {
                "co_employer_famli_contribution": 440,
                "co_employer_additional_state_payroll_tax": 440,
            },
            id="CO",
        ),
        pytest.param(
            "DC",
            {
                "dc_employer_paid_leave_tax": 750,
                "dc_employer_additional_state_payroll_tax": 750,
            },
            id="DC",
        ),
        pytest.param(
            "DE",
            {
                "de_employer_paid_leave_contribution": 400,
                "de_employer_additional_state_payroll_tax": 400,
            },
            id="DE",
        ),
        pytest.param(
            "MA",
            {
                "ma_employer_paid_leave_contribution": 420,
                "ma_employer_additional_state_payroll_tax": 420,
            },
            id="MA",
        ),
        pytest.param(
            "ME",
            {
                "me_employer_paid_leave_contribution": 500,
                "me_employer_additional_state_payroll_tax": 500,
            },
            id="ME",
        ),
        pytest.param(
            "MN",
            {
                "mn_employer_paid_leave_contribution": 440,
                "mn_employer_additional_state_payroll_tax": 440,
            },
            id="MN",
        ),
        pytest.param(
            "OR",
            {
                "or_employer_paid_leave_contribution": 400,
                "or_employer_additional_state_payroll_tax": 400,
            },
            id="OR",
        ),
        pytest.param(
            "RI",
            {
                "ri_employer_job_development_fund_tax": 64.68,
                "ri_employer_additional_state_payroll_tax": 64.68,
            },
            id="RI",
        ),
        pytest.param(
            "VT",
            {
                "vt_employer_child_care_contribution": 330,
                "vt_employer_additional_state_payroll_tax": 330,
            },
            id="VT",
        ),
        pytest.param(
            "WA",
            {
                "wa_employer_paid_leave_contribution": 322.841,
                "wa_employer_additional_state_payroll_tax": 322.841,
            },
            id="WA",
        ),
    ],
)
def test_employer_state_payroll_contributions(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(state_code)

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount, abs=0.01)

    employer_state_components = sum(
        calculate(sim, variable)
        for variable in (
            "employer_state_unemployment_tax",
            "employer_additional_state_payroll_tax",
        )
    )
    assert calculate(sim, "employer_state_payroll_tax") == pytest.approx(
        employer_state_components
    )

    employer_components = sum(
        calculate(sim, variable)
        for variable in (
            "employer_social_security_tax",
            "employer_medicare_tax",
            "employer_federal_unemployment_tax",
            "employer_state_payroll_tax",
            "employer_local_payroll_tax",
        )
    )
    assert calculate(sim, "employer_payroll_tax") == pytest.approx(employer_components)


@pytest.mark.parametrize(
    ("state_code", "headcount", "variable"),
    [
        pytest.param("CO", 9, "co_employer_famli_contribution", id="CO"),
        pytest.param("MA", 24, "ma_employer_paid_leave_contribution", id="MA"),
        pytest.param("ME", 14, "me_employer_paid_leave_contribution", id="ME"),
        pytest.param("OR", 24, "or_employer_paid_leave_contribution", id="OR"),
        pytest.param("WA", 49, "wa_employer_paid_leave_contribution", id="WA"),
    ],
)
def test_small_employer_thresholds_zero_employer_paid_leave_share(
    state_code: str, headcount: int, variable: str
):
    sim = make_simulation(state_code, employer_headcount=headcount)

    assert calculate(sim, variable) == 0


@pytest.mark.parametrize(
    ("small_employer_minimum", "small_employee", "small_employer"),
    [
        # A small employer minimum above the 75% small employer premium
        # leaves employees nothing ("the remaining portion, if any").
        pytest.param(0.8, 0, 750, id="employee-floor"),
        # A negative minimum can't make employees pay more than the premium.
        pytest.param(-0.1, 750, 0, id="employee-cap"),
    ],
)
def test_minnesota_paid_leave_shares_follow_the_parameters(
    small_employer_minimum: float, small_employee: float, small_employer: float
):
    # The employee portion is derived from the rate and the employer minimums
    # (Minn. Stat. 268B.14, subds. 3 and 5a(b)), so a reform of either reaches
    # both sides.
    paid_leave = "gov.states.mn.tax.payroll.paid_leave"
    reform = Reform.from_dict(
        {
            f"{paid_leave}.rate": {
                "2025-01-01.2025-12-31": 0.01,
                "2026-01-01.2026-12-31": 0.01,
            },
            f"{paid_leave}.employer_minimum_share": {"2026-01-01.2026-12-31": 0.6},
            f"{paid_leave}.small_employer.employer_minimum_share": {
                "2026-01-01.2026-12-31": small_employer_minimum
            },
        },
        country_id="us",
    )
    people = {
        name: {
            "age": {PERIOD: 30},
            "employment_income": {"2025": WAGES, PERIOD: WAGES},
            "employer_headcount": {"2025": headcount, PERIOD: headcount},
            "employer_total_mn_paid_leave_taxable_wages": {PERIOD: WAGES},
        }
        for name, headcount in (("large", 100), ("small", 30))
    }
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(reform=(reform,)),
        situation={
            "people": people,
            "households": {
                "household": {
                    "members": list(people),
                    "state_code": {"2025": "MN", PERIOD: "MN"},
                }
            },
            "tax_units": {"tax_unit": {"members": list(people)}},
            "spm_units": {"spm_unit": {"members": list(people)}},
            "families": {"family": {"members": list(people)}},
            "marital_units": {
                f"{name}_marital_unit": {"members": [name]} for name in people
            },
        },
    )

    # Large: 1% premium, 40% of it deductible. Small: 75% * 1% premium.
    assert sim.calculate("mn_paid_leave_premium", PERIOD) == pytest.approx([1_000, 750])
    assert sim.calculate(
        "mn_employee_paid_leave_contribution", PERIOD
    ) == pytest.approx([400, small_employee])
    assert sim.calculate(
        "mn_employer_paid_leave_contribution", PERIOD
    ) == pytest.approx([600, small_employer])
    # The employer-level path reads the same derived rates.
    assert sim.calculate(
        "employer_total_additional_state_payroll_tax", PERIOD
    ) == pytest.approx([600, small_employer])
    # In 2025 the reform sets only the rate, so the shares keep their
    # statutory values: the employer pays 1% - 0.5% = 0.5% of wages, or for
    # a small employer 0.75% - (0.75% - 0.25%) = 0.25%.
    assert sim.calculate("mn_paid_leave_premium", "2025") == pytest.approx([1_000, 750])
    assert sim.calculate(
        "mn_employer_paid_leave_contribution", "2025"
    ) == pytest.approx([500, 250])


def test_minnesota_small_employer_wage_limit_rounds_half_up():
    # 150% * $73,991 / 4 = $27,746.625, which rounds half up to $27,746.63
    # (half to even would give $27,746.62). In 2027, 150% * $73,989.02 / 4 =
    # $27,745.8825, which rounds to $27,745.88 (rounding up would give
    # $27,745.89).
    reform = Reform.from_dict(
        {
            "gov.states.mn.tax.payroll.paid_leave.small_employer.state_average_annual_wage": {
                "2026-01-01.2026-12-31": 73_991,
                "2027-01-01.2027-12-31": 73_989.02,
            },
        },
        country_id="us",
    )
    people = {
        name: {
            "age": {PERIOD: 30},
            "employment_income": {PERIOD: WAGES},
            "employer_headcount": {PERIOD: 10, "2027": 10},
            "mn_paid_leave_employer_average_quarterly_wage": {
                PERIOD: average_wage_2026,
                "2027": average_wage_2027,
            },
        }
        for name, average_wage_2026, average_wage_2027 in (
            ("at_limit", 27_746.63, 27_745.88),
            ("above", 27_746.64, 27_745.89),
        )
    }
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(reform=(reform,)),
        situation={
            "people": people,
            "households": {
                "household": {
                    "members": list(people),
                    "state_code": {PERIOD: "MN", "2027": "MN"},
                }
            },
            "tax_units": {"tax_unit": {"members": list(people)}},
            "spm_units": {"spm_unit": {"members": list(people)}},
            "families": {"family": {"members": list(people)}},
            "marital_units": {
                f"{name}_marital_unit": {"members": [name]} for name in people
            },
        },
    )

    assert sim.calculate("mn_paid_leave_small_employer", PERIOD).tolist() == [
        True,
        False,
    ]
    assert sim.calculate("mn_paid_leave_small_employer", "2027").tolist() == [
        True,
        False,
    ]


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param(
            "CO",
            {
                "co_famli_taxable_wages": 7_000,
                "co_employee_famli_contribution": 30.8,
                "co_employer_famli_contribution": 30.8,
            },
            id="CO",
        ),
        pytest.param(
            "DC",
            {
                "dc_paid_leave_taxable_wages": 7_000,
                "dc_employer_paid_leave_tax": 52.5,
            },
            id="DC",
        ),
        pytest.param(
            "MA",
            {
                "ma_paid_leave_taxable_wages": 7_000,
                "ma_employee_paid_leave_contribution": 32.2,
                "ma_employer_paid_leave_contribution": 29.4,
                "ma_taxable_earnings_for_state_unemployment_tax": 7_000,
                "taxable_earnings_for_state_unemployment_tax": 7_000,
            },
            id="MA",
        ),
        pytest.param(
            "ME",
            {
                "me_paid_leave_taxable_wages": 7_000,
                "me_employee_paid_leave_contribution": 35,
                "me_employer_paid_leave_contribution": 35,
            },
            id="ME",
        ),
        pytest.param(
            "MN",
            {
                "mn_paid_leave_taxable_wages": 7_000,
                "mn_employee_paid_leave_contribution": 30.8,
                "mn_employer_paid_leave_contribution": 30.8,
            },
            id="MN",
        ),
        pytest.param(
            "NJ",
            {
                "nj_temporary_disability_insurance_taxable_wages": 7_000,
                "nj_family_leave_insurance_taxable_wages": 7_000,
                "nj_employee_temporary_disability_insurance_contribution": 13.3,
                "nj_employee_family_leave_insurance_contribution": 16.1,
                "nj_taxable_earnings_for_state_unemployment_tax": 7_000,
                "taxable_earnings_for_state_unemployment_tax": 7_000,
            },
            id="NJ",
        ),
        pytest.param(
            "NY",
            {
                "ny_paid_family_leave_taxable_wages": 7_000,
                "ny_disability_benefits_taxable_wages": 7_000,
                "ny_employee_paid_family_leave_contribution": 30.24,
                "ny_employee_disability_benefits_contribution": 31.2,
            },
            id="NY",
        ),
        pytest.param(
            "OR",
            {
                "or_paid_leave_taxable_wages": 7_000,
                "or_employee_paid_leave_contribution": 42,
                "or_employer_paid_leave_contribution": 28,
            },
            id="OR",
        ),
        pytest.param(
            "PA",
            {
                "pa_employee_unemployment_compensation_contribution": 4.9,
                "pa_employee_state_payroll_tax": 4.9,
            },
            id="PA",
        ),
    ],
)
def test_state_payroll_gross_wage_bases_include_pre_tax_deductions(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(
        state_code,
        employment_income=7_000,
        health_savings_account_payroll_contributions=1_000,
        pre_tax_health_insurance_premiums=1_000,
        traditional_401k_contributions=1_000,
    )

    assert calculate(sim, "payroll_tax_gross_wages") == pytest.approx(5_000)
    assert calculate(sim, "irs_employment_income") == pytest.approx(4_000)
    assert calculate(sim, "taxable_earnings_for_social_security") == pytest.approx(
        5_000
    )

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param("CO", {"co_famli_taxable_wages": 184_500}, id="CO"),
        pytest.param("MA", {"ma_paid_leave_taxable_wages": 184_500}, id="MA"),
        pytest.param("ME", {"me_paid_leave_taxable_wages": 184_500}, id="ME"),
        pytest.param("OR", {"or_paid_leave_taxable_wages": 184_500}, id="OR"),
        pytest.param("WA", {"wa_paid_leave_taxable_wages": 184_500}, id="WA"),
    ],
)
def test_state_payroll_social_security_capped_wage_bases(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(state_code, employment_income=200_000)

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount)


def test_connecticut_paid_leave_uses_fica_taxable_wages():
    sim = make_simulation(
        "CT",
        employment_income=7_000,
        health_savings_account_payroll_contributions=1_000,
        pre_tax_health_insurance_premiums=1_000,
        traditional_401k_contributions=1_000,
    )

    assert calculate(sim, "payroll_tax_gross_wages") == pytest.approx(5_000)
    assert calculate(sim, "irs_employment_income") == pytest.approx(4_000)
    assert calculate(sim, "ct_employee_paid_leave_contribution") == pytest.approx(
        25, abs=0.01
    )


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param(
            "CA",
            {
                "ca_taxable_earnings_for_state_unemployment_tax": 7_000,
                "taxable_earnings_for_state_unemployment_tax": 7_000,
            },
            id="CA",
        ),
        pytest.param(
            "MA",
            {
                "ma_taxable_earnings_for_state_unemployment_tax": 15_000,
                "taxable_earnings_for_state_unemployment_tax": 15_000,
            },
            id="MA",
        ),
        pytest.param(
            "NJ",
            {
                "nj_temporary_disability_insurance_taxable_wages": 171_100,
                "nj_family_leave_insurance_taxable_wages": 171_100,
                "nj_taxable_earnings_for_state_unemployment_tax": 44_800,
                "taxable_earnings_for_state_unemployment_tax": 44_800,
            },
            id="NJ",
        ),
        pytest.param(
            "RI",
            {
                "ri_temporary_disability_insurance_taxable_wages": 100_000,
                "ri_taxable_earnings_for_state_unemployment_tax": 30_800,
                "taxable_earnings_for_state_unemployment_tax": 30_800,
            },
            id="RI",
        ),
    ],
)
def test_state_payroll_state_specific_wage_base_caps(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(state_code, employment_income=200_000)

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount)


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param(
            "OR",
            {
                "or_statewide_transit_taxable_wages": 4_000,
                "or_employee_statewide_transit_tax": 4,
            },
            id="OR",
        ),
        pytest.param(
            "RI",
            {
                "ri_temporary_disability_insurance_taxable_wages": 4_000,
                "ri_employee_temporary_disability_insurance_contribution": 44,
                "ri_taxable_earnings_for_state_unemployment_tax": 4_000,
                "taxable_earnings_for_state_unemployment_tax": 4_000,
            },
            id="RI",
        ),
        pytest.param(
            "VT",
            {
                "vt_child_care_contribution_wages": 4_000,
                "vt_employee_child_care_contribution": 4.4,
                "vt_employer_child_care_contribution": 13.2,
            },
            id="VT",
        ),
    ],
)
def test_state_payroll_income_tax_wage_bases_exclude_pre_tax_deductions(
    state_code: str, expected: dict[str, float]
):
    sim = make_simulation(
        state_code,
        employment_income=7_000,
        health_savings_account_payroll_contributions=1_000,
        pre_tax_health_insurance_premiums=1_000,
        traditional_401k_contributions=1_000,
    )

    assert calculate(sim, "payroll_tax_gross_wages") == pytest.approx(5_000)
    assert calculate(sim, "irs_employment_income") == pytest.approx(4_000)

    for variable, amount in expected.items():
        assert calculate(sim, variable) == pytest.approx(amount, abs=0.01)


def test_washington_payroll_gross_wage_base_excludes_tips_not_pre_tax_deductions():
    sim = make_simulation(
        "WA",
        employment_income=8_000,
        health_savings_account_payroll_contributions=1_000,
        pre_tax_health_insurance_premiums=1_000,
        tip_income=1_000,
        traditional_401k_contributions=1_000,
    )

    assert calculate(sim, "payroll_tax_gross_wages") == pytest.approx(6_000)
    assert calculate(sim, "irs_employment_income") == pytest.approx(5_000)
    assert calculate(sim, "wa_long_term_care_taxable_wages") == pytest.approx(7_000)
    assert calculate(sim, "wa_paid_leave_taxable_wages") == pytest.approx(7_000)
    assert calculate(sim, "wa_employee_paid_leave_contribution") == pytest.approx(
        56.51, abs=0.01
    )
    assert calculate(sim, "wa_employer_paid_leave_contribution") == pytest.approx(
        22.6, abs=0.01
    )
    assert calculate(sim, "wa_employee_long_term_care_contribution") == pytest.approx(
        40.6, abs=0.01
    )


@pytest.mark.parametrize(
    ("headcount", "expected_rate", "expected_contribution"),
    [
        pytest.param(5, 0, 0, id="small-employer-exempt"),
        pytest.param(20, 0.0032, 160, id="medium-employer-parental-only"),
        pytest.param(30, 0.008, 400, id="full-coverage-employer"),
    ],
)
def test_delaware_paid_leave_headcount_tiers(
    headcount: int, expected_rate: float, expected_contribution: float
):
    sim = make_simulation("DE", employer_headcount=headcount, employment_income=50_000)

    assert calculate(sim, "de_paid_leave_contribution_rate") == pytest.approx(
        expected_rate
    )
    assert calculate(sim, "de_employee_paid_leave_contribution") == pytest.approx(
        expected_contribution * 0.5
    )
    assert calculate(sim, "de_employer_paid_leave_contribution") == pytest.approx(
        expected_contribution * 0.5
    )


@pytest.mark.parametrize(
    (
        "county",
        "quarterly_override",
        "headcount",
        "expected_quarterly_payroll",
        "expected_tax",
    ),
    [
        pytest.param(
            "NEW_YORK_COUNTY_NY",
            3_000_000,
            100,
            3_000_000,
            895,
            id="zone-1-override",
        ),
        pytest.param(
            "WESTCHESTER_COUNTY_NY",
            3_000_000,
            100,
            3_000_000,
            635,
            id="zone-2-override",
        ),
        pytest.param(
            "ALBANY_COUNTY_NY",
            3_000_000,
            100,
            3_000_000,
            0,
            id="outside-mctd",
        ),
        pytest.param(
            "NEW_YORK_COUNTY_NY",
            -1,
            100,
            2_500_000,
            600,
            id="zone-1-proxy",
        ),
    ],
)
def test_new_york_mctmt_employer_tax(
    county: str,
    quarterly_override: float,
    headcount: int,
    expected_quarterly_payroll: float,
    expected_tax: float,
):
    sim = make_simulation(
        "NY",
        county=county,
        employer_headcount=headcount,
        employer_quarterly_payroll_expense_override=quarterly_override,
    )

    assert calculate(
        sim, "ny_mctmt_employer_quarterly_payroll_expense"
    ) == pytest.approx(expected_quarterly_payroll)
    assert calculate(sim, "ny_mctmt_employer_tax") == pytest.approx(
        expected_tax, abs=0.01
    )
    assert calculate(sim, "employer_local_payroll_tax") == pytest.approx(
        expected_tax, abs=0.01
    )


@pytest.mark.parametrize(
    ("state_code", "headcount", "ss_taxable", "state_ui_taxable", "expected"),
    [
        pytest.param("CA", 100, WAGES, 7_000, 7, id="CA"),
        pytest.param("CO", 100, WAGES, 9_000, 440, id="CO"),
        pytest.param("DC", 100, WAGES, 9_000, 750, id="DC"),
        pytest.param("DE", 100, WAGES, 9_000, 400, id="DE"),
        pytest.param("MA", 100, WAGES, 9_000, 420, id="MA"),
        pytest.param("ME", 100, WAGES, 9_000, 500, id="ME"),
        pytest.param("MN", 100, WAGES, 9_000, 440, id="MN"),
        pytest.param("OR", 100, WAGES, 9_000, 400, id="OR"),
        pytest.param("RI", 100, WAGES, 29_200, 61.32, id="RI"),
        pytest.param("VT", 100, WAGES, 9_000, 330, id="VT"),
        pytest.param("WA", 100, WAGES, 9_000, 322.841, id="WA"),
    ],
)
def test_employer_total_additional_state_payroll_tax(
    state_code: str,
    headcount: int,
    ss_taxable: float,
    state_ui_taxable: float,
    expected: float,
):
    sim = make_employer_total_simulation(
        state_code,
        employer_headcount=headcount,
        employer_total_taxable_earnings_for_social_security=ss_taxable,
        employer_total_taxable_earnings_for_state_unemployment_tax=state_ui_taxable,
    )

    assert calculate(
        sim, "employer_total_additional_state_payroll_tax"
    ) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    ("state_code", "expected"),
    [
        pytest.param("CA", 4, id="CA"),
        pytest.param("CO", 30.8, id="CO"),
        pytest.param("DC", 52.5, id="DC"),
        pytest.param("DE", 20, id="DE"),
        pytest.param("MA", 29.4, id="MA"),
        pytest.param("ME", 35, id="ME"),
        pytest.param("MN", 30.8, id="MN"),
        pytest.param("OR", 28, id="OR"),
        pytest.param("RI", 8.4, id="RI"),
        pytest.param("VT", 13.2, id="VT"),
        pytest.param("WA", 22.6, id="WA"),
    ],
)
def test_employer_total_additional_state_payroll_tax_uses_state_specific_wage_bases(
    state_code: str,
    expected: float,
):
    sim = make_employer_total_simulation(
        state_code,
        employer_total_payroll_tax_gross_wages=5_000,
        employer_total_taxable_earnings_for_social_security=5_000,
        employer_total_co_famli_taxable_wages=7_000,
        employer_total_dc_paid_leave_taxable_wages=7_000,
        employer_total_ma_paid_leave_taxable_wages=7_000,
        employer_total_me_paid_leave_taxable_wages=7_000,
        employer_total_mn_paid_leave_taxable_wages=7_000,
        employer_total_or_paid_leave_taxable_wages=7_000,
        employer_total_vt_child_care_contribution_wages=4_000,
        employer_total_wa_paid_leave_taxable_wages=7_000,
        employer_total_taxable_earnings_for_state_unemployment_tax=4_000,
    )

    assert calculate(
        sim, "employer_total_additional_state_payroll_tax"
    ) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    ("zone_1_quarterly_payroll", "zone_2_quarterly_payroll", "expected"),
    [
        pytest.param(3_000_000, 0, 107_400, id="zone-1"),
        pytest.param(0, 3_000_000, 76_200, id="zone-2"),
        pytest.param(2_500_000, 0, 60_000, id="top-threshold-exclusive"),
    ],
)
def test_ny_mctmt_total_employer_tax(
    zone_1_quarterly_payroll: float,
    zone_2_quarterly_payroll: float,
    expected: float,
):
    sim = make_employer_total_simulation(
        "NY",
        employer_total_taxable_earnings_for_state_unemployment_tax=0,
        employer_ny_mctmt_zone_1_quarterly_payroll_expense=zone_1_quarterly_payroll,
        employer_ny_mctmt_zone_2_quarterly_payroll_expense=zone_2_quarterly_payroll,
    )

    assert calculate(sim, "ny_mctmt_total_employer_tax") == pytest.approx(
        expected, abs=0.01
    )
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(
        expected, abs=0.01
    )


def test_colorado_total_business_occupational_privilege_taxes():
    sim = make_employer_total_simulation(
        "CO",
        employer_total_co_denver_occupational_privilege_tax_employee_months=12,
        employer_total_co_denver_occupational_privilege_tax_owner_months=6,
        employer_total_co_glendale_occupational_privilege_tax_employee_months=12,
        employer_total_co_glendale_occupational_privilege_tax_owner_months=12,
        employer_total_co_greenwood_village_occupational_privilege_tax_employee_months=12,
        employer_total_co_greenwood_village_occupational_privilege_tax_owner_months=6,
        employer_total_co_sheridan_occupational_privilege_tax_employee_months=12,
    )

    assert calculate(
        sim, "co_denver_total_business_occupational_privilege_tax"
    ) == pytest.approx(72)
    assert calculate(
        sim, "co_glendale_total_business_occupational_privilege_tax"
    ) == pytest.approx(120)
    assert calculate(
        sim, "co_greenwood_village_total_business_occupational_privilege_tax"
    ) == pytest.approx(36)
    assert calculate(
        sim, "co_sheridan_total_business_occupational_privilege_tax"
    ) == pytest.approx(36)
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(264)


def test_oregon_total_local_payroll_taxes():
    sim = make_employer_total_simulation(
        "OR",
        employer_total_or_trimet_taxable_wages=1_000_000,
        employer_total_or_lane_transit_district_taxable_wages=1_000_000,
    )

    assert calculate(sim, "or_trimet_total_payroll_tax") == pytest.approx(8_237)
    assert calculate(
        sim, "or_lane_transit_district_total_payroll_tax"
    ) == pytest.approx(8_000)
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(16_237)


@pytest.mark.parametrize(
    (
        "prior_year_total",
        "current_year_total",
        "lower_band_taxable_payroll",
        "upper_band_taxable_payroll",
        "expected",
    ),
    [
        pytest.param(
            9_000_000,
            20_000_000,
            1_000_000,
            500_000,
            0,
            id="below-subject-threshold",
        ),
        pytest.param(
            10_000_000,
            20_000_000,
            1_000_000,
            500_000,
            16_515,
            id="lower-schedule",
        ),
        pytest.param(
            10_000_000,
            200_000_000,
            1_000_000,
            500_000,
            17_580,
            id="middle-schedule",
        ),
        pytest.param(
            10_000_000,
            2_000_000_000,
            1_000_000,
            500_000,
            27_705,
            id="top-schedule",
        ),
    ],
)
def test_seattle_total_payroll_expense_tax(
    prior_year_total: float,
    current_year_total: float,
    lower_band_taxable_payroll: float,
    upper_band_taxable_payroll: float,
    expected: float,
):
    sim = make_employer_total_simulation(
        "WA",
        employer_total_wa_seattle_payroll_expense_prior_year_total=prior_year_total,
        employer_total_wa_seattle_payroll_expense_current_year_total=current_year_total,
        employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll=lower_band_taxable_payroll,
        employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll=upper_band_taxable_payroll,
    )

    assert calculate(sim, "wa_seattle_total_payroll_expense_tax") == pytest.approx(
        expected
    )
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(expected)


def test_st_louis_total_payroll_expense_tax():
    sim = make_employer_total_simulation(
        "MO", employer_total_mo_st_louis_payroll_expense=1_000_000
    )

    assert calculate(sim, "mo_st_louis_total_payroll_expense_tax") == pytest.approx(
        5_000
    )
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(5_000)
    # Missouri's 2026 new employer rate comes to 2.376% (2.7% less 12%) on $9,000.
    assert calculate(sim, "employer_total_payroll_tax") == pytest.approx(12_905.84)
    assert calculate(sim, "employer_total_cost_of_employment") == pytest.approx(
        112_905.84
    )


def test_seattle_total_social_housing_tax():
    sim = make_employer_total_simulation(
        "WA",
        employer_total_wa_seattle_payroll_expense_prior_year_total=10_000_000,
        employer_total_wa_seattle_payroll_expense_current_year_total=20_000_000,
        employer_total_wa_seattle_payroll_expense_lower_band_taxable_payroll=1_000_000,
        employer_total_wa_seattle_payroll_expense_upper_band_taxable_payroll=500_000,
        employer_total_wa_seattle_social_housing_excess_compensation=500_000,
    )

    assert calculate(sim, "wa_seattle_total_social_housing_tax") == pytest.approx(
        25_000
    )
    assert calculate(sim, "employer_total_local_payroll_tax") == pytest.approx(41_515)


def test_employer_total_payroll_tax_aggregates_employer_inputs():
    sim = make_employer_total_simulation("TX")

    assert calculate(sim, "employer_total_social_security_tax") == pytest.approx(6_200)
    assert calculate(sim, "employer_total_medicare_tax") == pytest.approx(1_450)
    assert calculate(sim, "employer_total_federal_unemployment_tax") == pytest.approx(
        42
    )
    assert calculate(sim, "employer_total_state_unemployment_tax") == pytest.approx(243)
    assert calculate(sim, "employer_total_state_payroll_tax") == pytest.approx(243)
    assert calculate(sim, "employer_total_payroll_tax") == pytest.approx(7_935)
    assert calculate(sim, "employer_total_cost_of_employment") == pytest.approx(107_935)


def test_employee_state_payroll_tax_flows_into_household_net_income():
    # Isolate the state payroll tax difference using the same SPM geography.
    wa_sim = make_simulation("WA", spm={"geography_kind": "national"})
    tx_sim = make_simulation("TX", spm={"geography_kind": "national"})

    wa_state_payroll_tax = calculate(wa_sim, "employee_state_payroll_tax")
    household_tax_difference = calculate(
        wa_sim, "household_tax_before_refundable_credits"
    ) - calculate(tx_sim, "household_tax_before_refundable_credits")
    household_net_income_difference = calculate(
        tx_sim, "household_net_income"
    ) - calculate(wa_sim, "household_net_income")

    assert household_tax_difference == pytest.approx(wa_state_payroll_tax, abs=0.01)
    assert household_net_income_difference == pytest.approx(
        wa_state_payroll_tax, abs=0.01
    )
