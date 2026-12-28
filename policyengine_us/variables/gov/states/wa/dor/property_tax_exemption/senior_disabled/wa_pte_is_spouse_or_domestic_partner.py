from policyengine_us.model_api import *


class wa_pte_is_spouse_or_domestic_partner(Variable):
    value_type = bool
    entity = Person
    label = (
        "Spouse or domestic partner of the Washington property tax exemption claimant"
    )
    documentation = (
        "Enter true for a tax dependent who is the claimant's spouse or "
        "domestic partner and lives in the residence with the claimant. "
        "False means no entry. Report other occupying co-owners through "
        "wa_pte_cotenant_disposable_income instead."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383"
