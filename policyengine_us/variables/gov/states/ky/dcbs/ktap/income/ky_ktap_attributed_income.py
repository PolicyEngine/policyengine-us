from policyengine_us.model_api import *


class ky_ktap_attributed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Income of a stepparent or other nonmember left for the Kentucky K-TAP group after the Section 7 deductions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=10",
    )
    defined_for = StateCode.KY
