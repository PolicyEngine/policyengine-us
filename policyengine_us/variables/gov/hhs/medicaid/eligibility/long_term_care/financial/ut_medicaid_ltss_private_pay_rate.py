from policyengine_us.model_api import *


class ut_medicaid_ltss_private_pay_rate(Variable):
    value_type = float
    entity = Person
    label = "Utah Medicaid LTSS facility monthly private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly private-pay rate at the Utah nursing facility or medical "
        "institution (Utah Admin. Code R414-304-11(15); Utah DHHS Manual "
        "§ 463-1(C)(2)). When supplied (>= 0), Utah institutional Medicaid "
        "income eligibility requires the member's cost-of-care contribution "
        "to be less than or equal to this private-pay rate; when omitted "
        "(-1 sentinel), falls back to medicaid_ltss_cost_of_care. Resets to "
        "-1 in unspecified months."
    )
    reference = (
        "https://adminrules.utah.gov/public/rule/R414-304/Current%20Rules",
        "https://oepmanuals.dhhs.utah.gov/Medicaid/463-1.htm",
    )

    def formula(person, period, parameters):
        return -1
