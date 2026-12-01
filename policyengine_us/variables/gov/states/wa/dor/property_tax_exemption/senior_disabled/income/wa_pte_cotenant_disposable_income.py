from policyengine_us.model_api import *


class wa_pte_cotenant_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = "Washington Senior/Disabled PTE cotenant disposable income"
    defined_for = StateCode.WA
    documentation = (
        "Enter the total disposable income of resident co-owners whose income "
        "is outside the claimant's return, including dependent co-owners, "
        "and of a spouse or domestic partner whose income is outside the "
        "return. Enter this total even if you supply their person-level "
        "income. The reported total defaults to zero."
    )
    reference = ("https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",)
