from policyengine_us.model_api import *


class mi_ccap_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by Michigan Child Development and Care"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 5, 9
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/500.pdf#page=5",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=31",
    )

    def formula(person, period, parameters):
        recurring = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        withheld = person("railroad_benefits_overpayment_withheld", period)
        return max_(recurring - max_(withheld, 0), 0)
