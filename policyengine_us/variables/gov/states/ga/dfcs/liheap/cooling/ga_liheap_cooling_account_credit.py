from policyengine_us.model_api import *


class ga_liheap_cooling_account_credit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Credit balance on the Georgia LIHEAP cooling account at application"
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/GA_Plan_2026.pdf#page=11"
    )
