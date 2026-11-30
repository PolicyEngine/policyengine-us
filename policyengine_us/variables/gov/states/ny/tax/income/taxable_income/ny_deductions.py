from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    get_ny_itemization_branch,
    require_matching_spouse_elections,
)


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
        itemizes = tax_unit("ny_itemizes", period)
        if not itemizes.any():
            return standard

        p = parameters(period).gov.states.ny.tax.income.deductions.itemized
        if p.federal_itemization_required:
            branch = get_ny_itemization_branch(tax_unit, period, itemizes=True)
            itemizes = itemizes & branch.calculate("tax_unit_itemizes", period)
        itemizes = require_matching_spouse_elections(tax_unit, period, itemizes)
        itemized = tax_unit("ny_itemized_deductions", period)
        # Section 613 recomputes liability with the larger standard deduction.
        return where(itemizes, max_(itemized, standard), standard)
