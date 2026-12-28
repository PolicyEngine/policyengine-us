from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class me_ccap_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the child's Maine CCAP family"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15",
        "https://www.law.cornell.edu/regulations/maine/10-148-C-M-R-ch-6-SS-2",
    )

    def formula(person, period, parameters):
        child = person("me_ccap_eligible_child", period)
        independent = person("is_in_foster_care", period)
        if parameters(period).gov.states.me.dhhs.ccap.income.use_parent_ids:
            # The older chart also covers adults acting in loco parentis.
            first, second = co_resident_parent_indices(person, period)
            known = (person("parent_1_id", period.this_year) != 0) & (
                person("parent_2_id", period.this_year) != 0
            )
            independent = independent | (known & (first < 0) & (second < 0))

        children_only = person.spm_unit.any(child) & ~person.spm_unit.any(
            child & ~independent
        )
        return ~person("me_ccap_outside_family", period) & (~children_only | child)
