from policyengine_us.model_api import *


class wa_pte_partner_death_year(Variable):
    value_type = int
    entity = Person
    label = "Calendar year the Washington exemption claimant's spouse or domestic partner died"
    definition_period = YEAR
    documentation = (
        "Enter it for the surviving spouse or domestic partner who claims the "
        "exemption, with wa_pte_late_partner_received_exemption and "
        "wa_pte_owner_occupant. The survivor test carries this person's last "
        "answer forward until replaced. Enter zero to clear it."
    )
    reference = "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-130"
