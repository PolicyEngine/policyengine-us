from policyengine_us.model_api import *


def _standard_or_itemized_deduction(tax_unit, period):
    return where(
        tax_unit("tax_unit_itemizes", period),
        tax_unit("itemized_taxable_income_deductions", period),
        tax_unit("standard_deduction", period),
    )


class ia_modified_income_deduction_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal deductions added back to Iowa modified income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.5.pdf#page=1",
        "https://revenue.iowa.gov/media/2754/download?inline#page=1",
        "https://revenue.iowa.gov/media/4152/download?inline#page=10",
        "https://revenue.iowa.gov/media/4435/download?inline#page=10",
        "https://uscode.house.gov/us/usc/t26/s151/",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula_2023(tax_unit, period, parameters):
        agi = tax_unit("adjusted_gross_income", period)
        return min_(_standard_or_itemized_deduction(tax_unit, period), max_(0, agi))

    def formula_2024(tax_unit, period, parameters):
        # Iowa line 2 includes the full standard or itemized deduction.
        # The worksheet lists QBI separately.
        return _standard_or_itemized_deduction(tax_unit, period)

    def formula_2025(tax_unit, period, parameters):
        deduction = _standard_or_itemized_deduction(tax_unit, period)
        # Iowa treats the enhanced senior deduction as a personal exemption. It is
        # added back only while the federal deduction exists, for tax years that
        # begin before 2029 (26 U.S.C. 151(d)(5)(C)(i)).
        federal = parameters(period).gov.irs.deductions.deductions_if_not_itemizing
        if "additional_senior_deduction" not in federal:
            return deduction
        return deduction + tax_unit("additional_senior_deduction", period)
