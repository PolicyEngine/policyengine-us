from policyengine_us.model_api import *


class wa_pte_is_spouse_or_domestic_partner(Variable):
    value_type = bool
    entity = Person
    label = (
        "Spouse or domestic partner of the Washington property tax exemption claimant"
    )
    documentation = (
        "Enter true for the claimant's spouse or registered domestic partner "
        "living in the residence, including a filer who claims the owner as "
        "a dependent. False or blank reports no relationship. Enter only "
        "other occupying co-owners' disposable income through "
        "wa_pte_cotenant_disposable_income instead."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-100",  # (14)
    )
