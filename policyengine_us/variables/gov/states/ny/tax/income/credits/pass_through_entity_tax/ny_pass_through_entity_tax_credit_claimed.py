from policyengine_us.model_api import *


class ny_pass_through_entity_tax_credit_claimed(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Claims a New York State or City pass-through entity tax credit"
    documentation = (
        "Whether the tax unit claims a positive New York State pass-through entity "
        "tax credit (Tax Law § 606(kkk)) or New York City pass-through entity tax "
        "credit (Tax Law § 1310(g))."
    )
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/863",
        "https://www.nysenate.gov/legislation/laws/TAX/870",
        "https://www.nysenate.gov/legislation/laws/TAX/1310",
        "https://www.tax.ny.gov/pdf/2025/inc/it270_2025_fill_in.pdf#page=1",
        "https://www.tax.ny.gov/pdf/2025/inc/it653_2025_fill_in.pdf",
    )
    defined_for = StateCode.NY
    default_value = False

    def formula(tax_unit, period, parameters):
        state_credit = tax_unit("ny_pass_through_entity_tax_credit", period)
        city_credit = tax_unit("nyc_pass_through_entity_tax_credit", period)
        return (state_credit > 0) | (city_credit > 0)
