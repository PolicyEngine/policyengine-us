from policyengine_us.model_api import *


class ia_pension_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Iowa pension exclusion"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2650/download?inline#page=27",
        "https://revenue.iowa.gov/media/2721/download?inline#page=26",
        # Iowa Code 422.7(19), PDF pages 6-7
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=6",
        # 2026 IA 1040 Expanded Instructions, Schedule 1 line 7, PDF pages 63-64
        "https://revenue.iowa.gov/media/4687/download?inline#page=63",
    )
    defined_for = "ia_pension_exclusion_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.tax.income.pension_exclusion
        pension = add(person, period, p.sources)
        # Iowa Code 422.7(19)(c)(2): a surviving spouse who is neither disabled
        # nor of the minimum age excludes only the amount received as a result
        # of the death of the decedent.
        own_qualified = (person("age", period) >= p.minimum_age) | person(
            "is_permanently_and_totally_disabled", period
        )
        survivor_only = (
            person("ia_pension_exclusion_survivor_eligible", period) & ~own_qualified
        )
        survivor_benefits = max_(person("pension_survivors", period), 0)
        pension = where(survivor_only, min_(pension, survivor_benefits), pension)
        eligible = person("ia_pension_exclusion_eligible", period)
        eligible_pension = pension * eligible
        filing_status = person.tax_unit("filing_status", period)
        exclusion_cap = p.maximum_amount[filing_status]
        # The cap is a combined limit for the tax unit ("a married couple is
        # allowed a combined exclusion of up to $12,000"); allocate it across
        # eligible spouses in proportion to each one's pension income.
        unit_eligible_pension = person.tax_unit.sum(eligible_pension)
        unit_exclusion = min_(unit_eligible_pension, exclusion_cap)
        denominator = where(unit_eligible_pension > 0, unit_eligible_pension, 1)
        return eligible_pension / denominator * unit_exclusion
