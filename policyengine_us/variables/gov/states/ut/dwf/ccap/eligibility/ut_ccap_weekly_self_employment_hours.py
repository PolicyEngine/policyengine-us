from policyengine_us.model_api import *


class ut_ccap_weekly_self_employment_hours(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP usual weekly self-employment hours"
    unit = "hour"
    definition_period = YEAR
    defined_for = StateCode.UT
    default_value = -1
    documentation = (
        "Business hours included in the reported usual weekly work hours. "
        "Supply both on the same schedule. A value of -1 means the split "
        "was not reported."
    )
    reference = "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65"
