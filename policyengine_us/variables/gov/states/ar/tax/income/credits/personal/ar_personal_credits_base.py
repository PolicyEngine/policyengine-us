from policyengine_us.model_api import *


class ar_personal_credits_base(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas base personal credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf#page=1",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        # PDF pages 12, 14
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        regular, extra = personal_credits_by_table(tax_unit, period, parameters)
        # The joint table election does not apply if the spouses file separately.
        uses_low = tax_unit("ar_uses_low_income_tax_tables", period)
        separate = tax_unit("ar_files_separately", period)
        return regular + extra * (uses_low & ~separate)


def personal_credits_by_table(tax_unit, period, parameters):
    """Base credits and the extra 65 Special credits from waiving line 18."""
    person = tax_unit.members
    # Only head and spouse are eligible for the personal credit amounts
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    p = parameters(period).gov.states.ar.tax.income.credits.personal
    aged = person("age", period) >= p.age_threshold
    # Arkansas provides an additional "aged special" credit for people who
    # do not receive retirement or disability benefit exemptions.
    claims_pension_exemption = (
        person("ar_retirement_or_disability_benefits_exemption_person", period) > 0
    )
    # Before 2018, military retirement was reported on the same line as
    # pensions and claimed the same exemption.
    p_retirement = parameters(
        period
    ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
    claims_military_retirement_on_pension_line = (
        person("ar_military_retirement_income_person", period) > 0
    ) & (not p_retirement.military_retirement_fully_exempt)
    receives_retirement_or_disability_exemption = (
        claims_pension_exemption | claims_military_retirement_on_pension_line
    )
    aged_special = aged & ~receives_retirement_or_disability_exemption
    # Blind filers get an additional personal tax credit amount
    blind = person("is_blind", period)
    # Deaf filers get an additional personal tax credit amount
    deaf = person("is_deaf", period)
    # surviving spouse and head of household filers receive an additional credit amount
    filing_status = tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    surviving_spouse = filing_status == statuses.SURVIVING_SPOUSE
    hoh = filing_status == statuses.HEAD_OF_HOUSEHOLD
    filing_status_eligible = surviving_spouse | hoh

    personal_credit_count = tax_unit.sum(
        head_or_spouse
        * (
            1
            + aged.astype(int)
            + blind.astype(int)
            + deaf.astype(int)
            + aged_special.astype(int)
        )
    ) + filing_status_eligible.astype(int)
    extra = tax_unit.sum(
        head_or_spouse & aged & receives_retirement_or_disability_exemption
    )
    return personal_credit_count * p.amount.base, extra * p.amount.base
