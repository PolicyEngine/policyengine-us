from policyengine_us.model_api import *


class ky_ktap_corporate_interest(Variable):
    value_type = float
    entity = Person
    label = "Interest from corporations that counts for Kentucky K-TAP"
    documentation = (
        "The part of interest_income that a corporation pays. Without an entry, "
        "all interest counts as noncorporate and is excluded."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY
