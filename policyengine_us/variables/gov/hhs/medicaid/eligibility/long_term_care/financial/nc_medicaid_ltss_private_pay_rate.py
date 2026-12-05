from policyengine_us.model_api import *


class nc_medicaid_ltss_private_pay_rate(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS facility 31-day private pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly private pay rate for a 31-day month at the North Carolina "
        "long-term care facility, used in Step I Part C of DHB-5008B (Need "
        "Test at Facility's Private Rate for 31 Days) when gross monthly "
        "income exceeds the facility's 31-day Medicaid reimbursement rate "
        "(medicaid_ltss_cost_of_care). Step II patient monthly liability still "
        "compares against the Medicaid reimbursement rate (medicaid_ltss_cost_of_care). "
        "Resets to 0 in unspecified months so a single-month rate does not "
        "carry forward."
    )
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/DHB-5008B-ia.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=5",
    )

    def formula(person, period, parameters):
        return 0
