# Disposable income of co-owners who occupy the residence and are not the
# claimant or the spouse. This includes a tax unit dependent with an
# ownership interest, whose own income is otherwise left out. Per RCW
# 84.36.383(2), combined disposable income includes each cotenant's
# disposable income. Default is zero.
from policyengine_us.model_api import *


class wa_pte_cotenant_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = "Washington Senior/Disabled PTE cotenant disposable income"
    documentation = (
        "Yearly disposable income of co-owners who live in the home and are "
        "neither the claimant nor the spouse. A dependent who owns part of the "
        "home needs an entry here, because a dependent's own income is "
        "otherwise left out."
    )
    defined_for = StateCode.WA
    reference = ("https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",)
