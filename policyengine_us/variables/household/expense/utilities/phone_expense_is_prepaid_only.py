from policyengine_us.model_api import *


class phone_expense_is_prepaid_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "All phone costs are for prepaid cell phones"
    documentation = (
        "Leave false if any phone service is billed, including mixed plans. An "
        "entry also holds for later years until another one is entered."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://oig.wv.gov/media/5446/download?inline=#page=12"
