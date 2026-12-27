from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.tools.state_eitc_helpers import (
    calculate_eitc_like_amount,
)


class il_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "IL EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.illinois.gov/programs/eitc.html",
        # 35 ILCS 5/212 bases the IL EIC on the federal IRC 32 credit.
        "https://www.ilga.gov/legislation/ilcs/fulltext.asp?DocName=003500050K212",
        # IRC 32(c)(3)(A) applies the IRC 152(c) qualifying-child definition.
        "https://www.law.cornell.edu/uscode/text/26/32#c_3_A",
    )
    defined_for = StateCode.IL

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.il.tax.income.credits.eitc
        if not p.expansion_in_effect:
            # Before 2023 the IL EIC is a percentage of the federal credit
            # allowed, with no age or ITIN route (35 ILCS 5/212(a); Schedule
            # IL-E/EIC Step 4, lines 5 and 6).
            return tax_unit("eitc", period) * p.match
        person = tax_unit.members
        age = person("age", period)
        has_tin = has_taxpayer_number(person, period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Same qualifying-child test as the federal eitc_child_count, with an
        # ITIN accepted in place of a Social Security number.
        qualifying_child = person("is_eitc_qualifying_child", period) & has_tin
        child_count = tax_unit.sum(qualifying_child)
        filer_has_tin = tax_unit.sum(is_head_or_spouse & ~has_tin) == 0
        demographic_eligible = (child_count > 0) | tax_unit.any(
            is_head_or_spouse & (age >= p.childless_min_age)
        )
        state_eitc = calculate_eitc_like_amount(
            tax_unit,
            period,
            parameters,
            child_count,
            demographic_eligible,
            filer_has_tin,
        )
        return state_eitc * p.match
