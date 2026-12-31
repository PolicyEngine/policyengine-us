from policyengine_us.model_api import *


class mo_long_term_care_insurance_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri long-term care insurance deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Form MO-1040 Line 16: the long-term care insurance premiums paid, "
        "less the part the federal itemized medical expense deduction already "
        "took (Worksheet for Long-Term Care Insurance Deduction, lines A-H)."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=135.096",
        # PDF page 8, Line 16 and its worksheet.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2026.pdf#page=8",
    )
    defined_for = StateCode.MO

    def formula_2021(tax_unit, period, parameters):
        # RSMo 135.096.1 (as amended by 2021 H.B. 604) allows 100% of the
        # premiums for taxable years beginning after December 31, 2020.
        # Worksheet line A: premiums paid for qualified long-term care
        # insurance.
        premiums = add(tax_unit, period, ["long_term_health_insurance_premiums"])
        # Lines B-F: the premiums inside the federal medical deduction.
        medical_deduction = tax_unit("medical_expense_deduction", period)  # B
        medical_expenses = tax_unit("itemized_medical_expenses", period)  # C
        long_term_care_in_medical = tax_unit(
            "itemized_medical_expenses_long_term_care_premiums", period
        )  # D
        other_medical_expenses = medical_expenses - long_term_care_in_medical  # E
        deducted_premiums = max_(0, medical_deduction - other_medical_expenses)  # F
        # Lines B-F apply only to a federal itemizer.
        itemizes = tax_unit("tax_unit_itemizes", period)
        # Line G (Line A without an itemized medical deduction).
        return max_(0, premiums - itemizes * deducted_premiums)
