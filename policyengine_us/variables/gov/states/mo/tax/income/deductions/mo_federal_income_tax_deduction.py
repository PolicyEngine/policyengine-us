from policyengine_us.model_api import *


class mo_federal_income_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri Federal income tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2021.pdf#page=7",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.171&bid=49937&hl=federal+income+tax+deduction%u2044",
    )
    defined_for = StateCode.MO

    def formula(tax_unit, period, parameters):
        # Deduct a capped share of federal income tax liability.
        # Add back the refundable credits that do not reduce Form 1040
        # Line 22 (recovery rebates, refundable CTC, 2021 refundable CDCC).
        # The EITC stays subtracted, as on the MO-1040 Line 9 worksheet.
        p = parameters(period).gov.states.mo.tax.income.deductions.federal_income_tax
        # income_tax isn't reduced by the part of these credits that the filer's
        # immigration status denies, which is the part beyond the tax. Take it
        # off here, or adding back a whole credit would count that part as tax.
        # The base is then the tax less the whole EITC, as for other filers.
        uncapped_federal_income_tax_ignoring_credits = add(
            tax_unit, period, ["income_tax"] + p.ignored_credits
        ) - tax_unit("refundable_credits_denied_by_immigration_status", period)
        # Limit to nonnegative tax.
        federal_income_tax_ignoring_credits = max_(
            0, uncapped_federal_income_tax_ignoring_credits
        )
        # Apply rate based on MO AGI.
        tax_unit_mo_agi = add(tax_unit, period, ["mo_adjusted_gross_income"])
        # Missouri returns use whole dollars, with 50 cents rounded up (2021
        # instructions, page 4), and the bands start at whole dollars.
        rate = p.rate.calc(np.floor(tax_unit_mo_agi + 0.5))
        uncapped = federal_income_tax_ignoring_credits * rate
        # Apply cap based on filing status.
        cap = p.cap[tax_unit("filing_status", period)]
        return min_(uncapped, cap)
