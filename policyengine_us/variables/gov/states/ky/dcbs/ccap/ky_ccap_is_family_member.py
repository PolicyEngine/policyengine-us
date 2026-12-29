from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ky_ccap_is_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Kentucky CCAP family"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1"

    def formula(person, period, parameters):
        # Estimate the family from the caregivers and their dependents.
        # Include siblings too old for ordinary care. A child can be a
        # family member even when reported as a non-caregiver.
        carer = person("ky_ccap_is_caretaker", period)
        uncertain = person("ky_ccap_may_be_caretaker", period)
        child = person("ky_ccap_eligible_child", period)
        minor = person("age_in_month", period) < 18
        first, second = co_resident_parent_indices(person, period.this_year)
        linked = ((first >= 0) & carer[first]) | ((second >= 0) & carer[second])
        # Retain the ordinary child roster when no caregiver is known,
        # including protective-services cases without an adult on the return.
        family = linked | person.tax_unit.any(carer) | ~person.spm_unit.any(carer)
        dependent = (minor | child) & family
        return carer | uncertain | dependent
