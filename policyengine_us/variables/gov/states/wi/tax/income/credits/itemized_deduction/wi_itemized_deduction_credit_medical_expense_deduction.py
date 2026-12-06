from policyengine_us.model_api import *


class wi_itemized_deduction_credit_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medical expense deduction for Wisconsin's itemized deduction credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # Wis. Stat. 71.07(5)(a)15 excludes medical care insurance deducted
        # under IRC 213 that is exempt under 71.05(6)(b)19, 35, 38 and 42.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5/a/15",
        # PDF pages 16-17: line 13 exceptions and the Worksheet for Medical
        # Care Insurance and Long-Term Care Insurance Allowable for the
        # Itemized Deduction Credit.
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-inst.pdf#page=16",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Worksheet line 4: the federal medical expense deduction (federal
        # Schedule A line 4).
        deduction = tax_unit("medical_expense_deduction", period)
        # Line 2: total medical expenses (federal Schedule A line 1).
        expenses = tax_unit("itemized_medical_expenses", period)
        # Line 1: medical care insurance premiums in that total, which leaves
        # out the premiums taken as a self-employed health insurance
        # deduction.
        premiums = add(tax_unit, period, ["medical_expense_health_insurance_premiums"])
        excluded_premiums = add(
            tax_unit,
            period,
            [
                "itemized_medical_expenses_excluded_premiums",
                "itemized_medical_expenses_excluded_dependent_premiums",
            ],
        )
        premiums_in_expenses = max_(0, premiums - excluded_premiums)
        # Line 3: the medical care insurance ratio. NOTE: the worksheet
        # carries it to four decimal places; the exact ratio is used. It is
        # capped at 1 for a supplied total below the computed premiums.
        ratio = min_(
            1,
            np.divide(
                premiums_in_expenses,
                expenses,
                out=np.zeros_like(expenses),
                where=expenses > 0,
            ),
        )
        # Line 5: the part of the deduction for medical care insurance.
        premium_deduction = deduction * ratio
        # Line 10: the rest of the deduction. Lines 6-9 and 13-14 for
        # long-term care insurance are not modeled, since Wisconsin's
        # long-term care insurance subtraction (Schedule SB line 7) is not.
        other_deduction = deduction - premium_deduction
        # Lines 11-12: the premium part less the premiums subtracted on
        # Schedule SB line 6.
        subtracted = tax_unit("wi_medical_care_insurance_subtraction", period)
        remaining_premium_deduction = max_(0, premium_deduction - subtracted)
        # Line 15.
        return other_deduction + remaining_premium_deduction
