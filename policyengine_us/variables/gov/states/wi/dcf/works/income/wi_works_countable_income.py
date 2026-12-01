from policyengine_us.model_api import *


class wi_works_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works countable income"
    unit = USD
    documentation = (
        "Disregards a dependent child's earnings and SSI. Uses age, secondary "
        "school attendance and tax-unit role to identify dependent children."
    )
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(c)",
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(b)1.",
        # PDF pages 134, 138-139
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=134",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        in_school = person("is_in_secondary_school", year)
        child_age = person("age", year) < where(in_school, p.student, p.non_student)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        dependent_child = child_age & ~head_or_spouse

        earnings = person("tanf_gross_earned_income", period)
        countable_earnings = spm_unit.sum(where(dependent_child, 0, earnings))
        adult = person("is_adult", year)
        ssi = person("ssi", period)
        countable_ssi = spm_unit.sum(where(adult & ~dependent_child, ssi, 0))

        # The federal TANF unearned-income total includes child support.
        unearned = spm_unit.sum(person("tanf_gross_unearned_income", period))
        child_support = spm_unit.sum(person("child_support_received", period))
        return countable_earnings + unearned - child_support + countable_ssi
