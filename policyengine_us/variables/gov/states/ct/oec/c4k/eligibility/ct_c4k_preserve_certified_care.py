from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.eligibility._entries_by_month import (
    set_entry_by_month,
)


class ct_c4k_preserve_certified_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_entry_by_month
    defined_for = StateCode.CT
    label = "Keep this child's certified Connecticut Care 4 Kids hours"
    reference = (
        "https://www.ctoec.org/forms-documents/12-month-eligibility-procedure.pdf#page=2",
        "https://www.ecfr.gov/current/title-45/section-98.21",
    )
    documentation = (
        "Set for a child with authorized care between determinations when "
        "household changes leave the certificate in effect and no reduction was "
        "requested. Supply the certified hours in childcare_hours_per_week."
    )

    def formula(person, period, parameters):
        return False
