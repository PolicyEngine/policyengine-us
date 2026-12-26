from policyengine_us.model_api import *


class me_529_plan_contributions_above_cap(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maine 529 plan contributions above the cap for one beneficiary"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The part of each beneficiary's 529 plan contributions above Maine's "
        "yearly cap for one beneficiary ($1,000 from 2023, $250 from 2007 to "
        "2015), added up over the beneficiaries. For example, $1,500 for one "
        "child and $300 for another in 2025 is $500 above the cap. At zero, "
        "the subtraction is the lesser of all contributions and the cap times "
        "the number of beneficiaries. That is too much when one beneficiary "
        "gets more than the cap and another gets less."
    )
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5122.html",  # 2(YY)
        "https://legislature.maine.gov/legis/bills/bills_122nd/chapters/PUBLIC519-176.asp",
    )
    defined_for = StateCode.ME
