from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)


class medicaid_worker_buy_in_working(Variable):
    entity = Person
    value_type = bool
    label = "Working in verified employment for the Medicaid buy-in"
    definition_period = MONTH
    documentation = (
        "Report current work in Arizona, Montana and Utah when earnings arrive "
        "later, after a job ends, or before self-employment is profitable."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/MA0510.htm",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/314_Medicaid_Work_Incentive_Program_%28MWI%29.htm",
    )

    def formula(person, period, parameters):
        return (
            worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings")
            > 0
        )
