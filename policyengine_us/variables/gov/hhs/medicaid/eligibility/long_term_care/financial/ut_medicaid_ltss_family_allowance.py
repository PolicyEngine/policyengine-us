from policyengine_us.model_api import *


class ut_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "Utah Medicaid LTSS dependent family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly dependent family member allowance deducted in Utah "
        "institutional cost-of-care contribution budgeting (Utah Admin. Code "
        "R414-304-11(11); DHHS Manual § 431-10). Resets to 0 in unspecified "
        "months."
    )
    reference = (
        "https://adminrules.utah.gov/public/rule/R414-304/Current%20Rules",
        "https://oepmanuals.dhhs.utah.gov/Medicaid/431-10.htm",
    )

    def formula(person, period, parameters):
        return 0
