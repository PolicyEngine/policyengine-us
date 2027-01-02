from policyengine_us.model_api import *


class k403b_long_service_catch_up_allowance(Variable):
    value_type = float
    entity = Person
    label = "Available 403(b) long-service catch-up allowance"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Additional elective deferrals available to a qualified employee "
        "under the section 403(b) plan's 15-year service rule, after applying "
        "the plan and statutory limits. The year’s 403(b) deferrals must reach "
        "the regular limit. Excess requests are cut proportionally, so if you "
        "use both plans, enter the amount actually deferred to each."
    )
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.403(b)-4#p-1.403(b)-4(c)(3)"
    )
