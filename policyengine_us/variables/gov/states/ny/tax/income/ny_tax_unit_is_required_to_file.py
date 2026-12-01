from policyengine_us.model_api import *


class ny_tax_unit_is_required_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Required to file a New York resident income tax return"
    documentation = (
        "Models the federal filing obligation and federal AGI plus New York "
        "additions tests. Supply the filing obligation if another provision "
        "applies, such as a lump-sum distribution subject to tax under section 603."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/TAX/651"  # (a)(1)

    def formula(tax_unit, period, parameters):
        income = add(tax_unit, period, ["adjusted_gross_income", "ny_additions"])
        threshold = min_(
            parameters(period).gov.states.ny.tax.income.filing_income_threshold,
            tax_unit("ny_standard_deduction", period),
        )
        return tax_unit("tax_unit_is_required_to_file", period) | (income > threshold)
