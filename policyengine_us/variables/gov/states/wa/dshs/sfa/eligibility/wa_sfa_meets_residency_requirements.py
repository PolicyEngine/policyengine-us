from policyengine_us.model_api import *


class wa_sfa_meets_residency_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Meets Washington SFA cash assistance residency requirements"
    definition_period = MONTH
    default_value = True
    documentation = (
        "For a person in a Washington household, set this to false if the "
        "person fails the cash assistance residency rules, including if "
        "they received comparable benefits from another state or tribe "
        "this month. The default uses the household's state code."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-468-0005"
