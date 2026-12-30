from policyengine_us.model_api import *


class ky_ktap_timely_wage_increase(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky K-TAP earnings from a wage increase reported on time"
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY
