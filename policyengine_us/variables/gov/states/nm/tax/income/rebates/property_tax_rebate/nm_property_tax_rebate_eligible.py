from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    property_rebate_income,
)


class nm_property_tax_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the New Mexico property tax rebate"
    definition_period = YEAR
    reference = (
        # PDF pages 17-18, 21: NMSA 1978, Section 7-2-18(A), (D), (E), (H).
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/HB0282.pdf#page=17",
        # 2023 PIT-RC instructions, PDF pages 81-82: modified gross income
        # includes both spouses on separate returns; age and income tests.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/90560f4e-0ef0-4e52-a003-878b84f858bb/PITbook2023.pdf#page=81",
        # 2025 PIT-RC instructions, PDF pages 82-83: the same rules.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=82",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.rebates.property_tax
        # Under NMSA 7-2-18(A) and (D), either spouse may qualify, but
        # the same filer must meet the age, dependency and custody tests.
        person = tax_unit.members
        months = person("is_incarcerated", period, options=[ADD])
        barred = months > p.max_inmate_months
        age_head = tax_unit("age_head", period)
        age_spouse = tax_unit("age_spouse", period)
        head_eligible = (
            (age_head >= p.age_eligibility)
            & ~tax_unit("head_is_dependent_elsewhere", period)
            & ~tax_unit.any(person("is_tax_unit_head", period) & barred)
        )
        spouse_eligible = (
            (age_spouse >= p.age_eligibility)
            & ~tax_unit("spouse_is_dependent_elsewhere", period)
            & ~tax_unit.any(person("is_tax_unit_spouse", period) & barred)
        )
        age_eligible = head_eligible | spouse_eligible
        income = property_rebate_income(tax_unit, period, parameters)
        return age_eligible & (income <= p.income_threshold)
