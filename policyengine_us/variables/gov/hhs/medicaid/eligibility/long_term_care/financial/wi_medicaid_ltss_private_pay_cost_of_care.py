from policyengine_us.model_api import *


class wi_medicaid_ltss_private_pay_cost_of_care(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin Medicaid LTSS facility private-pay monthly cost of care"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Explicit monthly facility private-pay institutional cost of care "
        "(or hospital average daily charge, $2,318.08 default if unlisted) "
        "used in Wisconsin DHS Worksheet 04 / MEH §§ 27.6.1-27.6.2 ILTC "
        "Monthly Need, separately from the projected Medicaid reimbursement "
        "rate entered on medicaid_ltss_cost_of_care for the statutory "
        "6-month SSI-method deductible under Approved State Plan WI-19-0011 "
        "pp. 29-30. When explicitly supplied (>= 0), Worksheet 04 uses this "
        "private-pay rate while the statutory 6-month SSI-method spenddown "
        "continues to use medicaid_ltss_cost_of_care (Medicaid rate). When "
        "omitted (-1), Worksheet 04 falls back to medicaid_ltss_cost_of_care. "
        "A monthly formula resets this input to -1 in unspecified months."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/27/27.6.htm",
        "https://www.dhs.wisconsin.gov/forms/f0/f01297.pdf",
    )

    def formula(person, period, parameters):
        return -1
