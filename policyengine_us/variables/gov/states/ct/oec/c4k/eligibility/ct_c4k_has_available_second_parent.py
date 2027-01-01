from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.eligibility._entries_by_month import (
    set_entry_by_month,
)


class ct_c4k_has_available_second_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_entry_by_month
    defined_for = StateCode.CT
    default_value = False
    label = (
        "Child has an available and capable second parent for Connecticut Care 4 Kids"
    )
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-04"
    documentation = (
        "For a child requesting care, set this when the applicant's spouse or "
        "the child's other parent lives with the child and is available and "
        "capable of providing care during all requested hours for the month."
    )

    def formula(person, period, parameters):
        return False
