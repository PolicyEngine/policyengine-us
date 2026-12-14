from policyengine_us.model_api import *


class mo_federal_income_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri Federal income tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2021.pdf#page=7",
        # Line 12 chart: "$25,000 or less" takes 35%.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2023.pdf#page=8",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.171&bid=49937&hl=federal+income+tax+deduction%u2044",
    )
    defined_for = StateCode.MO

    def formula(tax_unit, period, parameters):
        # Deduct a capped share of federal income tax liability.
        # Add back the refundable credits that do not reduce Form 1040
        # Line 22 (recovery rebates, refundable CTC, 2021 refundable CDCC).
        # The EITC stays subtracted, as on the MO-1040 Line 9 worksheet.
        p = parameters(period).gov.states.mo.tax.income.deductions.federal_income_tax
        uncapped_federal_income_tax_ignoring_credits = add(
            tax_unit, period, ["income_tax"] + p.ignored_credits
        )
        # Limit to nonnegative tax.
        federal_income_tax_ignoring_credits = max_(
            0, uncapped_federal_income_tax_ignoring_credits
        )
        # Apply rate based on MO AGI (Form MO-1040 Line 6, which can be
        # negative; the Line 12 chart's lowest range is "$25,000 or less").
        tax_unit_mo_agi = add(tax_unit, period, ["mo_adjusted_gross_income"])
        rate = p.rate.calc(max_(0, tax_unit_mo_agi))
        uncapped = federal_income_tax_ignoring_credits * rate
        # Apply cap based on filing status.
        cap = p.cap[tax_unit("filing_status", period)]
        return min_(uncapped, cap)
