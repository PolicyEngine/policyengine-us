from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.eligibility._entries_by_month import (
    set_entry_by_month,
)


class ct_c4k_second_parent_available_hours_per_week(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    set_input = set_entry_by_month
    quantity_type = QuantityType.STOCK
    defined_for = StateCode.CT
    label = "Weekly hours the second parent can cover for Connecticut Care 4 Kids"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-13"
    documentation = (
        "Enter only the requested weekly care hours that overlap with hours "
        "when the applicant's spouse or the child's other parent lives with "
        "the child and is available and capable of providing care. The entry "
        "counts only with the child's childcare_hours_per_week."
    )

    def formula(person, period, parameters):
        return 0
