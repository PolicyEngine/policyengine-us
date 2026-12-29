from policyengine_us.model_api import *


class ky_ktap_has_left_school(Variable):
    value_type = bool
    entity = Person
    label = "Left secondary school without a diploma for Kentucky K-TAP"
    documentation = (
        "Matters before April 2023 for a child of 16 or 17, who then had to "
        "attend school or be a graduate. Without an entry, the child counts as "
        "attending."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1"
    defined_for = StateCode.KY
