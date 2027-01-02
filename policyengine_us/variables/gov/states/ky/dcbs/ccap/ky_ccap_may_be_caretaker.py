from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    care_role,
    family_count,
    parents,
)


class ky_ccap_may_be_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Adult dependent who may be a Kentucky CCAP caretaker"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 1-3, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Preserve the income of ambiguous adult dependents without
        # requiring work hours of a sibling or retired relative.
        role = care_role(person, period)
        child = person("ky_ccap_eligible_child", period)
        known, other, _ = parents(person, period, role, child)
        return (
            (role == 0)
            & (person("age_in_month", period) >= 18)
            & ~person("is_tax_unit_head_or_spouse", period.this_year)
            & (family_count(person, period, known | other) == 0)
        )
