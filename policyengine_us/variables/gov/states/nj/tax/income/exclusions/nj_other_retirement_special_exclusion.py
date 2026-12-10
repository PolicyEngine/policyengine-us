from policyengine_us.model_api import *


class nj_other_retirement_special_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey Other Retirement Special Exclusion"
    unit = USD
    documentation = "New Jersey other retirement special exclusion"
    definition_period = YEAR
    reference = (
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=22",
        "https://law.justia.com/codes/new-jersey/2022/title-54a/section-54a-6-15/",
        # Worksheet D, "Age Requirement: 62 or older"
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=23",
        # GIT-1 & 2 (January 2026), Special Exclusion
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tgi-ee/git1&2.pdf#page=26",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:6-15(b): filers not covered by Social Security or
        # Railroad Retirement who would be eligible for benefits if covered.
        # Both spouses on a joint return must be uncovered, and the filer
        # (either spouse on a joint return) must be 62 or older on the last
        # day of the tax year, the earliest Social Security eligibility age
        # (GIT-1 & 2; Worksheet D "Age Requirement: 62 or older").
        p = parameters(period).gov.states.nj.tax.income.exclusions.retirement

        person = tax_unit.members
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        joint = filing_status == status.JOINT
        never_eligible_ss = person(
            "never_eligible_for_social_security_benefits", period
        )

        head_eligible = tax_unit.sum(is_head * never_eligible_ss)
        spouse_eligible = tax_unit.sum(is_spouse * never_eligible_ss)

        uncovered = where(
            joint,
            head_eligible * spouse_eligible,
            head_eligible,
        )

        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age_eligible = person("age", period) >= p.age_threshold
        filer_age_eligible = tax_unit.any(head_or_spouse & age_eligible)

        eligible = uncovered * filer_age_eligible
        return p.special_exclusion.amount[filing_status] * eligible
