from policyengine_us.model_api import *


class wa_sfa_has_completed_education_program(Variable):
    value_type = bool
    entity = Person
    label = "Has met the requirements to complete the WA SFA education program"
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005"
