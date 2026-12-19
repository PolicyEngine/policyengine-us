from policyengine_us.model_api import *


class va_tanf_dependent_care_monthly_hours(Variable):
    value_type = float
    entity = Person
    label = "Actual or expected hours worked for Virginia TANF dependent care"
    unit = "hour"
    definition_period = MONTH
    default_value = -1
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=54"
    documentation = (
        "Use for on-call or fluctuating work or when employment begins or ends "
        "in the budget month. Leave unset to use the ongoing weekly schedule."
    )
