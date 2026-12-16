from policyengine_us.model_api import *


class wa_sfa_meets_secondary_participation_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Meets WA SFA secondary education participation requirements"
    definition_period = MONTH
    default_value = True
    documentation = (
        "The school or training provider considers the student full time, "
        "meeting attendance requirements and making acceptable progress. "
        "By default, secondary or equivalent enrollment is treated as "
        "qualifying participation."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005"
