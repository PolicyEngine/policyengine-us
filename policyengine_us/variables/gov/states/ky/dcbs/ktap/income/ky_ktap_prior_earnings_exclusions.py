from policyengine_us.model_api import *


class ky_ktap_prior_earnings_exclusions(Variable):
    value_type = int
    entity = Person
    label = "Kentucky K-TAP full earnings exclusions used before this period"
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY
