from policyengine_us.model_api import *


class ky_ktap_earnings_month(Variable):
    value_type = int
    entity = Person
    label = "Consecutive month of Kentucky K-TAP qualifying earnings"
    documentation = (
        "Enter one for the first full month, continuing across calendar years. "
        "Zero leaves the calendar-month estimate in place."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY
