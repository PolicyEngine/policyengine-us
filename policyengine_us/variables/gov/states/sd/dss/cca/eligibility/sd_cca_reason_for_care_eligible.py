from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class sd_cca_reason_for_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota CCA reason-for-care eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=21",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:03",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:03.01",
    )

    def formula(person, period, parameters):
        # A child needs care when every caretaker is in an approved activity
        # or when the child receives or needs protective services
        # (ARSD 67:47:01:03), mirroring the federal CCDF reason-for-care
        # pattern.
        parent_activity_eligible = person.spm_unit("sd_cca_activity_eligible", period)
        if period.start.year >= 2025:
            # Manual 7.1. A dependent caretaker may be absent from the
            # head/spouse test. Count only this child's parents in the unit.
            year = period.this_year
            unit = person.spm_unit.reference_entity.members_entity_id
            active = person("sd_cca_parent_in_eligible_activity", period)
            approved = person.spm_unit("meets_ccdf_activity_test", year)
            for index in co_resident_parent_indices(person, year):
                parent = np.maximum(index, 0)
                in_unit = (index >= 0) & (unit[parent] == unit)
                parent_activity_eligible = parent_activity_eligible & (
                    ~in_unit | active[parent] | approved
                )
        protective_services = person(
            "receives_or_needs_protective_services", period.this_year
        )
        return parent_activity_eligible | protective_services
