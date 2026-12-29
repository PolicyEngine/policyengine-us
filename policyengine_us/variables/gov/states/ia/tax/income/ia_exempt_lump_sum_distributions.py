from policyengine_us.model_api import *


class ia_exempt_lump_sum_distributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Form 4972 lump-sum distributions exempt from Iowa tax"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The part of federal Form 4972 lump-sum distributions that Iowa Code "
        "422.5(7)(b) exempts for tax years beginning in 2025 or later. Enter "
        "the exempt amount if it depends on survivor status or on which "
        "spouse received the distribution."
    )
    defined_for = "ia_income_tax_base_applies"
    # PDF pages 3-4
    reference = "https://www.legis.iowa.gov/docs/code/2026/422.5.pdf#page=3"

    def formula_2025(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible = person("ia_pension_exclusion_eligible", period)
        # Form 4972 covers qualified retirement plan distributions.
        all_filers_eligible = ~tax_unit.any(filer & ~eligible)
        lump_sum = tax_unit("form_4972_lumpsum_distributions", period)
        return where(all_filers_eligible, lump_sum, 0)
