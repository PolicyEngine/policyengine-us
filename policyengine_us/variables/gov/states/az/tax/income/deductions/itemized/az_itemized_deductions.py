from policyengine_us.model_api import *


class az_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona Itemized Deductions"
    unit = USD
    documentation = "Arizona Form 140 Schedule A"
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://law.justia.com/codes/arizona/2022/title-43/section-43-1042/",
        "https://www.azleg.gov/ars/43/01042.htm",
        "https://www.azleg.gov/ars/43/01021.htm",
        "https://www.azleg.gov/ars/43/01029.htm",
        "https://azdor.gov/forms/individual/itemized-deduction-adjustments-form",
        "https://azdor.gov/forms/individual/form-140-resident-personal-income-tax-form-calculating",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        gov = parameters(period).gov
        p = gov.irs.deductions
        az_itemized = gov.states.az.tax.income.deductions.itemized
        # Medical and charitable are handled separately below; the state and
        # local tax deduction is also handled separately so Arizona can cap it.
        # Arizona adds the federal claim of right repayment deduction back to
        # Arizona gross income (A.R.S. 43-1021(9)) and computes its tax
        # without it (A.R.S. 43-1029), so it gives no net Arizona deduction.
        # Leaving it out here gives the same taxable income for an Arizona
        # itemizer, but Arizona AGI is not raised by the addition, and the
        # Arizona claim of right credit is not modeled.
        deductions = [
            deduction
            for deduction in p.itemized_deductions
            if deduction
            not in [
                "medical_expense_deduction",
                "charitable_deduction",
                "salt_deduction",
                "claim_of_right_deduction",
            ]
        ]
        federal_deductions = add(tax_unit, period, deductions)
        # Per A.R.S. 43-1042(D) (HB 4168, TY2026+), Arizona caps the state and
        # local tax itemized deduction in lieu of IRC 164(b)(7). The cap is a
        # flat amount before 2026 (the cap parameter is infinite, so the full
        # federal SALT deduction passes through unchanged).
        # NOTE: The bill states a single $10,000 cap with no single-vs-MFJ
        # split, so it applies as a flat amount regardless of filing status.
        salt_deduction = tax_unit("salt_deduction", period)
        capped_salt_deduction = min_(salt_deduction, az_itemized.salt_cap)
        # Arizona allows a complete deduction for medical and dental expenses
        medical_expenses = tax_unit("itemized_medical_expenses", period)

        charitable_deduction = tax_unit("az_itemized_charitable_deduction", period)
        total = (
            federal_deductions
            + capped_salt_deduction
            + medical_expenses
            + charitable_deduction
        )

        limitation = p.itemized.limitation
        if not (limitation.applies and limitation.obbb.applies):
            return total

        # Apply section 68 after Arizona's adjustments under A.R.S. 43-1042.
        filing_status = tax_unit("filing_status", period)
        top_rate_threshold = gov.irs.income.bracket.thresholds["6"][filing_status]
        # Section 68 uses the QBI deduction the filer would get if itemizing.
        itemizing = get_itemization_branch(tax_unit, period, itemizes=True)
        taxable_income = itemizing.calculate(
            "taxable_income_before_itemized_deductions", period
        )
        excess = max_(taxable_income - top_rate_threshold, 0)
        return total - limitation.obbb.rate * min_(total, excess)
