from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    caregivers,
)


class ky_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky CCAP caretaker for the income and activity tests"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Sections 1(1), (11), (28) and 4(1).
        return caregivers(person, period)
