from policyengine_us.model_api import *


class ar_personal_credits_base(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas base personal credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-307/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-5/section-26-51-501/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf#page=1",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Only head and spouse are eligible for the personal credit amounts
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        p = parameters(period).gov.states.ar.tax.income.credits.personal
        aged = person("age", period) >= p.age_threshold
        # Arkansas provides an additional "65 Special" credit ($20 under
        # A.C.A. § 26-51-307(d)(1)) for aged filers who do not claim a
        # retirement or disability benefits exemption.
        receives_retirement_or_disability_exemption = person(
            "ar_claims_retirement_or_disability_benefits_exemption_person",
            period,
        )
        aged_special = aged & ~receives_retirement_or_disability_exemption
        # Blind, deaf, and ordinary age 65+ filers each receive an additional
        # unindexed $20 credit under A.C.A. § 26-51-501(a)(1)(B)-(D), (a)(2)(B)
        # (CPI-U indexing in § 26-51-501(e)(1)(B) applies only to the adjusted
        # individual and joint credits in § 26-51-501(d)(1)-(2)).
        blind = person("is_blind", period)
        deaf = person("is_deaf", period)
        # Surviving spouse and head of household filers receive the adjusted
        # joint credit (2x the adjusted individual credit).
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        surviving_spouse = filing_status == statuses.SURVIVING_SPOUSE
        hoh = filing_status == statuses.HEAD_OF_HOUSEHOLD
        filing_status_eligible = surviving_spouse | hoh

        indexed_credit_count = tax_unit.sum(
            head_or_spouse.astype(int)
        ) + filing_status_eligible.astype(int)
        additional_credit_count = tax_unit.sum(
            head_or_spouse * (aged.astype(int) + blind.astype(int) + deaf.astype(int))
        )
        aged_special_count = tax_unit.sum(head_or_spouse * aged_special.astype(int))
        return (
            indexed_credit_count * p.amount.base
            + additional_credit_count * p.amount.additional
            + aged_special_count * p.amount.aged_special
        )
