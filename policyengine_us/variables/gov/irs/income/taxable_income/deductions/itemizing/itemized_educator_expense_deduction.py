from policyengine_us.model_api import *


class itemized_educator_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Itemized educator expense deduction"
    unit = USD
    documentation = (
        "Itemized deduction for educator expenses not deducted above the "
        "line, for taxable years beginning after 2025. It is not a "
        "miscellaneous itemized deduction (section 67(b)(13)), so neither "
        "the two percent floor nor the section 67(h) disallowance applies."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/67#b_13",
        # Public Law 119-21, section 70110
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
    )

    def formula_2026(tax_unit, period, parameters):
        # A dependent's expenses are on the dependent's own return, as with
        # educator_expense_ald.
        return tax_unit_non_dep_sum(
            "itemized_educator_expense_deduction_person", tax_unit, period
        )
