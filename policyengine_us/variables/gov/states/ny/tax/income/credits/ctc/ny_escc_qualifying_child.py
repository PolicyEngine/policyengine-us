from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


class ny_escc_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies as a child for NY Empire State Child Credit"
    documentation = (
        "Whether a child qualifies for the NY Empire State Child Credit. "
        "Unlike the federal CTC, NY allows children with ITINs to qualify "
        "for the enhanced ESCC (2025-2027). Under NY Tax Law "
        "606(c-1)(1-a)(D)(i), a child must meet the relationship test. "
        "Only recorded relationships can rule a child out. For a child "
        "placed for foster care or adoption, set is_related_to_head_or_spouse "
        "to true."
    )
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # (c-1)(1-a)(D)(i)
    defined_for = "is_tax_unit_dependent"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.ctc
        age = person("age", period)
        # NY ESCC allows both SSN and ITIN holders
        # (decoupled from federal CTC SSN requirement)
        has_valid_id = has_taxpayer_number(person, period)
        age_eligible = age < p.post_2024.amount.thresholds[-1]
        meets_minimum_age = age >= p.minimum_age
        qualifies = has_valid_id & age_eligible & meets_minimum_age
        if p.post_2024.in_effect:
            return qualifies & ~fails_child_relationship_test(person, period)
        return qualifies
