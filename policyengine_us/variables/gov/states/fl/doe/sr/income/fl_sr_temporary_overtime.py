from policyengine_us.model_api import *


class fl_sr_temporary_overtime(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    default_value = 0
    defined_for = StateCode.FL
    label = "Temporary overtime excluded from Florida School Readiness wages"
    documentation = (
        "Annual nonrecurring overtime included in this person's employment "
        "income that Florida treats as a temporary increase. Leave at zero "
        "for recurring overtime or when no exclusion is identified."
    )
    # Florida CCDF State Plan section 2.2.5
    reference = "https://cdn.fldoe.org/file/20628/2025-2027CCDFStatePlan.pdf"
