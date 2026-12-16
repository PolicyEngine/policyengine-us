from policyengine_us.model_api import *


class medicaid_working_disabled_buy_in_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid working disabled Buy-In annual premium"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://hfs.illinois.gov/medicalprograms/hbwd/premiums.html",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )

    adds = ["medicaid_working_disabled_buy_in_premium_person"]
