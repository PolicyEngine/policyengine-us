from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
        age = person("age_in_month", period)
        first, second = co_resident_parent_indices(person, period.this_year)
        linked = ((first >= 0) & carer[first]) | ((second >= 0) & carer[second])
        # Retain the ordinary child roster when no caregiver is known,
        # including protective-services cases without an adult on the return.
        family = linked | person.tax_unit.any(carer) | ~person.spm_unit.any(carer)
        # MS 3570 includes children at home until their 19th birthday.
        # Use tax dependency only to infer the relationship without IDs.
        filer = person("is_tax_unit_head_or_spouse", period.this_year)
        on_caretaker_return = person.tax_unit.any(carer & filer)
        older_dependent = (
            (age >= 18)
            & (age < 19)
            & (
                linked
                | (
                    person("is_tax_unit_dependent", period.this_year)
                    & ~has_parent_ids(person, period.this_year)
                    & on_caretaker_return
                )
            )
        )
        dependent = ((age < 18) | child | older_dependent) & family
        return carer | uncertain | dependent
