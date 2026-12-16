from policyengine_us.model_api import *


class surviving_spouse_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for surviving spouse filing status"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#a_1_B",
        "https://www.law.cornell.edu/uscode/text/26/152#f_1",
        "https://www.irs.gov/pub/irs-prior/p501--2020.pdf#page=9",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        surviving_spouse_head = tax_unit.any(
            person("is_tax_unit_head", period) & person("is_surviving_spouse", period)
        )
        # IRC 2(a)(1)(B) names sons, daughters and stepchildren, including
        # adopted children. An unrelated foster placement can satisfy
        # 152(f)(1)(A)(ii) alone, which suffices for 7703(b) only.
        has_child = tax_unit.any(
            person("is_tax_unit_dependent", period)
            & person("is_irs_child_of_filer", period)
            & person("is_related_to_head_or_spouse", period)
        )
        return surviving_spouse_head & has_child & ~tax_unit("tax_unit_married", period)
