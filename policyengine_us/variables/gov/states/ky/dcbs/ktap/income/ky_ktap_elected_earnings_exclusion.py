from policyengine_us.model_api import *


class ky_ktap_elected_earnings_exclusion(Variable):
    value_type = bool
    entity = Person
    label = "Elected the Kentucky K-TAP exclusion for earnings acquired after approval"
    documentation = (
        "Enter for each month of the elected period only if the job or raise "
        "was acquired after K-TAP approval."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY
