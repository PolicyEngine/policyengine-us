from policyengine_us.model_api import *


class me_529_plan_contributions_above_cap(Variable):
    value_type = float
    default_value = -1
    entity = TaxUnit
    label = "Maine 529 plan contributions above the cap for one beneficiary"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The part of each beneficiary's 529 plan contributions above Maine's "
        "yearly cap for one beneficiary ($1,000 from 2023, $250 from 2007 to "
        "2015), added up over the beneficiaries. For example, $1,500 for one "
        "child and $300 for another in 2025 is $500 above the cap. Enter zero "
        "when no beneficiary exceeds the cap. The default (-1) means unknown. "
        "From 2023, the model then caps only the total, at $1,000 times the "
        "number of beneficiaries, so a family that paid more than $1,000 for "
        "one of them can get too much. For example, a couple that paid $3,970, "
        "$10, $10 and $10 enters $2,970 and gets $1,030, and without the entry "
        "$4,000. For 2015, several beneficiaries with more than $250 in total "
        "get nothing until this is entered, zero included."
    )
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5122.html",  # 2(YY)
        "https://legislature.maine.gov/legis/bills/bills_122nd/chapters/PUBLIC519-176.asp",
    )
    defined_for = StateCode.ME
