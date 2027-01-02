from policyengine_us.model_api import *


class ky_ktap_has_high_school_diploma(Variable):
    value_type = bool
    entity = Person
    label = "Has a high school diploma for Kentucky K-TAP"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY
