from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    joint_return_amount,
)


class nm_property_tax_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the New Mexico property tax rebate"
    definition_period = YEAR
    reference = (
        # PDF pages 17-18, 21: NMSA 1978, Section 7-2-18(A), (E), (H).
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
        # NMSA 7-2-18 allows the rebate to a resident 65 or over "who is not
        # a dependent of another individual", so the same filer must meet
        # both tests; on a joint return either spouse may.
        age_head = tax_unit("age_head", period)
        age_spouse = tax_unit("age_spouse", period)
        head_eligible = (age_head >= p.age_eligibility) & ~tax_unit(
            "head_is_dependent_elsewhere", period
        )
        spouse_eligible = (age_spouse >= p.age_eligibility) & ~tax_unit(
            "spouse_is_dependent_elsewhere", period
        )
        age_eligible = head_eligible | spouse_eligible
        income = joint_return_amount(
            tax_unit, period, tax_unit("nm_modified_gross_income", period)
        )
        return age_eligible & (income <= p.income_threshold)
