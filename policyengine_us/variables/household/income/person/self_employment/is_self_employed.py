from policyengine_us.model_api import *


class is_self_employed(Variable):
    value_type = bool
    entity = Person
    label = "Is self-employed"
    documentation = (
        "Whether the person is self-employed. The self-employed health "
        "insurance deduction requires it, including for a more-than-2% S "
        "corporation shareholder. Under the tip deduction's SSTB transition "
        "relief, it identifies a business that breaks even only when no "
        "wages and no other business income are entered "
        "(see tip_income_after_sstb_net_income_limit)."
    )
    definition_period = YEAR
