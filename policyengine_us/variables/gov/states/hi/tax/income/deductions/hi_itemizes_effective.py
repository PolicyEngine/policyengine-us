from policyengine_us.model_api import *


class hi_itemizes_effective(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes deductions on the Hawaii resident return"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://files.hawaii.gov/tax/legal/hrs/hrs_235.pdf#page=10",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/pdf/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec63.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        required = tax_unit("hi_required_to_itemize", period)
        election = tax_unit("hi_itemizes", period)
        return required | election
