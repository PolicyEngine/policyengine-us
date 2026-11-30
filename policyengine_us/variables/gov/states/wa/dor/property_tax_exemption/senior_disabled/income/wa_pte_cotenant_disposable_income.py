# Disposable income under RCW 84.36.383(2)-(3) from resident co-owners whose
# income is outside the claimant's return, including dependents who own
# part of the residence. Also include a spouse or domestic partner whose
# disposable income is outside the return. Default is zero.
from policyengine_us.model_api import *


class wa_pte_cotenant_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = "Washington Senior/Disabled PTE cotenant disposable income"
    defined_for = StateCode.WA
    reference = ("https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",)
