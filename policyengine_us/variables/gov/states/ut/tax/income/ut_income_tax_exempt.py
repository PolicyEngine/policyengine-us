from policyengine_us.model_api import *


class ut_income_tax_exempt(Variable):
    value_type = bool
    entity = TaxUnit
    label = "exempt from Utah income tax"
    unit = USD
    documentation = (
        "Utah Code §59-10-104.1 uses federal adjusted gross income through "
        "2025 and applies §59-10-114 additions and subtractions from 2026. "
        "The threshold is the basic standard deduction plus, for 2025 through "
        "2028, the federal senior deduction allowed under section 151(d)(5)(C)."
    )
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title59/Chapter10/C59-10-S104.1_1800010118000101.pdf",
        "https://le.utah.gov/xcode/Title59/Chapter10/C59-10-S104.1_2026010120250507.pdf",
        "https://uscode.house.gov/us/usc/t26/s151/#d-5-C",
        "https://files.tax.utah.gov/tax/forms/2025/tc-40inst.pdf#page=11",
        "https://files.tax.utah.gov/tax/forms/drafts/tc-40inst.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        federal_agi = tax_unit("adjusted_gross_income", period)
        basic_standard_deduction = tax_unit("basic_standard_deduction", period)
        senior_deduction = tax_unit("additional_senior_deduction", period)
        return federal_agi <= basic_standard_deduction + senior_deduction

    def formula_2026(tax_unit, period, parameters):
        # §59-10-104.1(1)(a) limits the income modifications to §59-10-114.
        # Candidate: us-ut:qualified-exempt-equitable-adjustments
        federal_agi = tax_unit("adjusted_gross_income", period)
        additions = tax_unit("ut_additions", period)
        subtractions = tax_unit("ut_subtractions", period)
        state_tax_refund = tax_unit("ut_state_tax_refund", period)
        modified_agi = federal_agi + additions - subtractions - state_tax_refund
        threshold = tax_unit("basic_standard_deduction", period)
        # 26 U.S.C. 151(d)(5)(C)(i) allows the senior deduction for taxable
        # years beginning before 2029. The federal list holds those years.
        federal_deductions = parameters(period).gov.irs.deductions
        if (
            "additional_senior_deduction"
            in federal_deductions.deductions_if_not_itemizing
        ):
            threshold = threshold + tax_unit("additional_senior_deduction", period)
        return modified_agi <= threshold
