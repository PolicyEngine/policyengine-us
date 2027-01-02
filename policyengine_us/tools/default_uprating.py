from policyengine_us.model_api import USD

DEFAULT_DOLLAR_INPUT_UPRATING = (
    "calibration.gov.cbo.income_by_source.adjusted_gross_income"
)

INPUT_VARIABLES = [
    "veterans_benefits",
    "other_credits",
    "tax_exempt_ira_distributions",
    "ssi_reported",
    "tax_exempt_403b_distributions",
    "taxable_ira_distributions",
    "taxable_roth_conversions",
    "w2_wages_from_qualified_business",
    "roth_ira_contributions_desired",
    "social_security_retirement",
    "domestic_production_ald",
    "social_security_disability",
    "health_savings_account_ald",
    "investment_income_elected_form_4952",
    "unemployment_compensation",
    "self_employment_income",
    "interest_deduction",
    "energy_efficient_home_improvement_credit",
    "spm_unit_net_income_reported",
    "roth_401k_contributions_desired",
    "spm_unit_pre_subsidy_childcare_expenses",
    "taxable_pension_income",
    "keogh_distributions",
    "social_security_survivors",
    "amt_foreign_tax_credit",
    "cdcc_relevant_expenses",
    "social_security",
    "workers_compensation",
    "self_employed_health_insurance_ald",
    "state_and_local_sales_or_income_tax",
    "child_support_received",
    "child_support_expense",
    "tax_exempt_sep_distributions",
    "salt_refund_income",
    "spm_unit_total_income_reported",
    "alimony_income",
    "prior_year_minimum_tax_credit",
    "self_employed_pension_contributions_desired",
    "taxable_unemployment_compensation",
    "employment_income_last_year",
    "taxable_sep_distributions",
    "miscellaneous_income",
    "short_term_capital_gains",
    "qualified_dividend_income",
    "tax_exempt_private_pension_income",
    "rental_income",
    "student_loan_interest",
    "tax_exempt_interest_income",
    "general_business_credit",
    "early_withdrawal_penalty",
    "spm_unit_weight",
    "casualty_loss",
    "partnership_s_corp_income",
    "taxable_interest_income",
    "non_sch_d_capital_gains",
    "farm_operations_income",
    "taxable_403b_distributions",
    "qualified_tuition_expenses",
    "disability_benefits",
    "taxable_401k_distributions",
    "farm_rent_income",
    "unreported_payroll_tax",
    "pfic_deferred_tax",
    "pfic_deferred_tax_interest",
    "household_employee_wages",
    "household_employee_unemployment_wages",
    "traditional_ira_contributions_desired",
    "tax_exempt_401k_distributions",
    "alimony_expense",
    "taxable_private_pension_income",
    "charitable_cash_donations",
    "non_qualified_dividend_income",
    "excess_withheld_payroll_tax",
    "health_insurance_premiums",
    "real_estate_taxes",
    "estate_income",
    "misc_deduction",
    "self_employed_pension_contribution_ald",
    "unrecaptured_section_1250_gain",
    "long_term_capital_gains_on_collectibles",
    "self_employment_income_last_year",
    "tax_exempt_pension_income",
    "employment_income",
    "foreign_tax_credit",
    "pre_tax_contributions",
    "social_security_dependents",
    "american_opportunity_credit",
    "charitable_non_cash_donations",
    "recapture_of_investment_credit",
    "savers_credit",
    "educator_expense",
    "long_term_capital_gains",
    "traditional_401k_contributions_desired",
    "strike_benefits",
    "tax_exempt_strike_benefits",
    "other_medical_expenses",
    "over_the_counter_health_expenses",
    "health_insurance_premiums_without_medicare_part_b",
    "other_health_insurance_premiums",
]


# Federal student loan balances are stocks held at their dataset value: no
# price or income index applies, and repayment is not rolled forward. Other
# debts, such as auto loan balances, keep their uprating.
NO_DEFAULT_UPRATING_VARIABLES = {
    "federal_student_loan_balance",
    "federal_parent_plus_loan_balance",
    "federal_ffel_loan_balance",
    # EAEDC uses verified equity balances and approved facility rates.
    "ma_eaedc_reported_non_home_equity",
    "ma_eaedc_rest_home_daily_rate",
    # What Maine paid on an unemployment claim before January 1 is a fact.
    "me_ui_benefits_already_paid_reported",
    # Mississippi TANF compares a reported equity balance with a fixed limit.
    "ms_tanf_reported_real_estate_equity",
    # Orange County General Relief compares one vehicle's reported net value
    # with a fixed $4,650.
    "ca_oc_general_relief_exempt_vehicle_equity",
    # 42 U.S.C. § 1396r-5(c)(1)(A): the institutionalization resource snapshot
    # is legally fixed at the start of continuous institutionalization and must
    # not be uprated by AGI across calendar years.
    "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
    # 8.281.500.15(B) NMAC: an established New Mexico CSRA persists across
    # calendar-year boundaries without AGI uprating absent a qualifying revision.
    "nm_medicaid_ltss_prior_csra_award",
    "nm_medicaid_ltss_prior_csra_award_precision_residual",
    # ORC 4141.01(R)(1): "the average weekly wage determined for the previous
    # benefit year" is a fact about a past claim.
    "oh_ui_prior_average_weekly_wage",
    # Keep each Oklahoma CCS certification at its reported nominal amount.
    "ok_ccs_certified_assets",
    # A claimant's unemployment insurance history: the weekly benefit amount set
    # for the prior benefit year and the wages earned since it began are facts,
    # e.g. Ala. Code § 25-4-77(a)(6), "the weekly benefit amount established for
    # the individual in the preceding benefit year". No index may move them.
    "ca_ui_high_quarter_wages_in_prior_benefit_year",
    "ks_ui_benefits_already_paid_reported",
    "mt_ui_benefits_already_paid_reported",
    "unemployment_insurance_benefits_already_paid",
    "unemployment_insurance_insured_wages_since_prior_benefit_year",
    "unemployment_insurance_prior_weekly_benefit_amount",
    "unemployment_insurance_wages_since_prior_benefit_year",
    # Former RCW 84.36.381(6): the assessor's frozen valuation of a residence.
    # Only an improvement or a new valuation changes it.
    "wa_pte_assessor_approved_value",
}

# An uprater scales an earlier dated input into later periods. Without an
# uprater or calculate_output, Core carries the latest input forward.
NO_DEFAULT_UPRATING_DATED_FLOWS = {
    # Missouri deducts each recovery in the month the board withholds it.
    "railroad_benefits_overpayment_withheld",
    # Railroad lump sums belong to the period entered.
    "railroad_benefits_retroactive_lump_sum",
    "railroad_benefits_nonretroactive_lump_sum",
    "railroad_benefits_lump_sum_received",
    # DC CCSP deducts nonrecurrent payments in the year entered.
    "dc_ccsp_nonrecurrent_railroad_benefits",
    "ny_pension_exclusion_one_time_nonqualifying_income",
    # Maine TANF counts each of these in the month entered.
    "me_tanf_cash_gifts",
    "me_tanf_workers_compensation_lump_sum",
    "me_tanf_workers_compensation_withholding",
    # DC TANF counts what another adult at home gives in the month entered.
    "dc_tanf_household_member_contribution",
    # Washington deducts care verified for the month of approval only.
    "wa_cash_verified_care",
}


# Data-year amounts are flows stated for one past year, so no index may move
# them when a file is extended or a later year is calculated.
DATA_YEAR_AMOUNTS = {
    # The data-year projection reads this as paid in its stated year.
    "social_security_retirement_data_year_reported",
    # The income reported for one Washington property tax assessment year.
    "wa_pte_reported_combined_disposable_income",
    # Oklahoma preceptor awards and unused balances apply only in the year entered.
    "ok_faculty_preceptor_credit_awarded",
    "ok_faculty_preceptor_credit_carryover",
}

# These amounts classify dispositions reported for a specific tax year.
ANNUAL_GAIN_CLASSIFICATION_INPUTS = {
    "long_term_noninvestment_capital_gains",
    "short_term_noninvestment_capital_gains",
}


# Amounts copied from one year's tax forms are flows that apply only to the
# year entered: calculate_annual_reported_input stops Core carrying them into
# another year, so there is no carried amount for an index to move. Three of
# them default to -1, "not supplied", which an index must not change either.
ANNUAL_REPORTED_AMOUNTS = {
    "business_gross_income_reported",
    "farm_gross_income_reported",
    "foreign_earned_income_exclusion_gross_person_reported",
    "railroad_benefit_repayments",
}


def _is_float_dollar_input(variable) -> bool:
    return (
        variable.is_input_variable()
        and variable.value_type is float
        and variable.unit == USD
    )


def add_default_uprating(system):
    for variable in system.variables.values():
        should_default = (
            variable.name not in NO_DEFAULT_UPRATING_VARIABLES
            and variable.name not in NO_DEFAULT_UPRATING_DATED_FLOWS
            and variable.name not in DATA_YEAR_AMOUNTS
            and variable.name not in ANNUAL_GAIN_CLASSIFICATION_INPUTS
            and variable.name not in ANNUAL_REPORTED_AMOUNTS
            and variable.is_input_variable()
            and (variable.name in INPUT_VARIABLES or _is_float_dollar_input(variable))
        )
        if should_default and variable.uprating is None:
            variable.uprating = DEFAULT_DOLLAR_INPUT_UPRATING
        system.variables[variable.name] = variable
