from policyengine_us.model_api import *


class wa_pte_late_partner_received_exemption(Variable):
    value_type = bool
    entity = Person
    label = "Late spouse or domestic partner received the Washington property tax exemption at death"
    definition_period = YEAR
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381"
