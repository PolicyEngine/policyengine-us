from policyengine_us.model_api import *


class wa_pte_is_spouse_or_domestic_partner(Variable):
    value_type = bool
    entity = Person
    label = (
        "Spouse or domestic partner of the Washington property tax exemption claimant"
    )
    documentation = (
        "Enter true for the claimant's spouse or registered domestic partner "
        "living in the residence if the two share a tax unit and one of them is "
        "a dependent in it, for example a filer who claims the owner as a "
        "dependent. False or blank reports no relationship. For any other "
        "partner outside the claimant's return, enter disposable income, Social "
        "Security included, in wa_pte_cotenant_disposable_income, like that of "
        "other occupying co-owners. If that partner shares the claimant's tax "
        "unit, also enter is_related_to_head_or_spouse as false. It keeps their "
        "Social Security off the claimant's return, so that it counts once."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-100",  # (14)
    )
