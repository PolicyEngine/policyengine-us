from policyengine_us.model_api import *


class wa_pte_partner_death_year(Variable):
    value_type = int
    entity = Person
    label = "Calendar year the Washington exemption claimant's spouse or domestic partner died"
    definition_period = YEAR
    reference = "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-130"
