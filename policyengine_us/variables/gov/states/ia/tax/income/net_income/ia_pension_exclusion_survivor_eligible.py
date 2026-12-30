from policyengine_us.model_api import *


class ia_pension_exclusion_survivor_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the Iowa pension exclusion as a surviving spouse"
    documentation = (
        "Whether a head or spouse is the surviving spouse of an individual who "
        "would have qualified for the Iowa pension exclusion on the basis of "
        "age for the tax year. Set deceased_spouse_age to the age the deceased "
        "spouse would have reached. A deceased spouse's disability, survivors "
        "with an insurable interest who are not spouses, and protection "
        "occupation pensions are not modeled."
    )
    definition_period = YEAR
    reference = (
        # Iowa Code 422.7(19)(a)(3) and (c)(2), PDF pages 6-7
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=6",
        # 2026 IA 1040 Expanded Instructions, Schedule 1 line 7, condition 3
        "https://revenue.iowa.gov/media/4687/download?inline#page=63",
    )
    defined_for = StateCode.IA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.tax.income.pension_exclusion
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        surviving_spouse = person("is_surviving_spouse", period)
        # The deceased spouse "would have qualified for the exemption" on the
        # basis of age if they would have reached the minimum age.
        deceased_age_eligible = person("deceased_spouse_age", period) >= p.minimum_age
        return is_head_or_spouse & surviving_spouse & deceased_age_eligible
