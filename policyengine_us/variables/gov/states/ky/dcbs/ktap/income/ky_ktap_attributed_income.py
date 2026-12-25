from policyengine_us.model_api import *


class ky_ktap_attributed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Income attributable to Kentucky K-TAP from nonmembers for the gross test"
    unit = USD
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6"
    defined_for = StateCode.KY
