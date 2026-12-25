from policyengine_us.model_api import *


class ky_ktap_exempt_interest(Variable):
    value_type = float
    entity = Person
    label = "Noncorporate interest excluded from Kentucky K-TAP income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        # The general interest input does not identify corporate interest.
        # Supply the exempt portion separately when the total includes it.
        return person("interest_income", period)
