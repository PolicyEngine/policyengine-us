from policyengine_us.model_api import *


class ny_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY income deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/613",
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.tax.ny.gov/pdf/2017/inc/it201i_2017.pdf#page=20",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        standard = tax_unit("ny_standard_deduction", period)
        itemizes = tax_unit("ny_itemized_election_applies", period)
        if not itemizes.any():
            return standard

        itemized = tax_unit("ny_itemized_deductions", period)
        # Section 613 recomputes liability with the larger standard deduction.
        return where(itemizes, max_(itemized, standard), standard)
