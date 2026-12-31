from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ssp._mi_ssp_budget import (
    couple_standard,
)


class mi_ssp_couple_amount(Variable):
    value_type = float
    entity = Person
    label = "Michigan SSP couple payment amount per spouse"
    unit = USD
    definition_period = MONTH
    defined_for = "mi_ssp_eligible"
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=2",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=4",
        # PDF pages 2-3
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/248.pdf#page=2",
    )

    def formula(person, period, parameters):
        category = person("mi_ssp_payment_category", period)
        return couple_standard(category, period, parameters) / 2
