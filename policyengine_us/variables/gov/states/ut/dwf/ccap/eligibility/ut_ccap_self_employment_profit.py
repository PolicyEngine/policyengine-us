from policyengine_us.model_api import *


class ut_ccap_self_employment_profit(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP net profit in monthly self-employment records"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    documentation = (
        "Self-employment earnings after expenses for the hours "
        "reported in ut_ccap_self_employment_hours in the same month."
    )
    reference = "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65"
