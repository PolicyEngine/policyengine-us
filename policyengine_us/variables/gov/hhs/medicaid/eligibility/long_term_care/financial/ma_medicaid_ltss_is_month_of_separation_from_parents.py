from policyengine_us.model_api import *


class ma_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts unmarried minor is in month of separation from parents"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether an unmarried Massachusetts institutional applicant under age "
        "18 is in the calendar month of admission/separation from the parental "
        "home, during which parental income and assets remain deemed under "
        "130 CMR 520.002(B)(3) (modeled as fail-closed UNMODELED). Resets to "
        "False in unspecified months."
    )
    reference = "https://www.sec.state.ma.us/reg_pub/pdf/100/130520.pdf#page=2"

    def formula(person, period, parameters):
        return False
