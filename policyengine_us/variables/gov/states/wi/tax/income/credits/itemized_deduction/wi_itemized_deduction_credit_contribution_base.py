from policyengine_us.model_api import *


class wi_itemized_deduction_credit_contribution_base(Variable):
    value_type = float
    entity = TaxUnit
    label = "Contribution base for Wisconsin's itemized deduction credit"
    unit = USD
    documentation = (
        "Federal adjusted gross income as computed for Wisconsin (Form 1, "
        "line 3), which the limits on charitable gifts use. It covers the "
        "dependent care exclusion and excess business losses, and what they "
        "change in taxable Social Security and the student loan interest "
        "deduction. It leaves out what they change in other income-based "
        "amounts, such as the IRA deduction, and the Schedule I differences "
        "the model has no inputs for, such as depreciation, business "
        "interest, research expenses, moving expenses and student loan "
        "discharges."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # AGI-based limits use Form 1 line 3. PDF page 16
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf#page=16",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleI-Inst.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        income = add(
            tax_unit,
            period,
            [
                "adjusted_gross_income",
                "wi_itemized_deduction_credit_income_adjustment",
                "wi_itemized_deduction_credit_social_security_adjustment",
            ],
        )
        deduction = tax_unit(
            "wi_itemized_deduction_credit_student_loan_interest_adjustment", period
        )
        return max_(income - deduction, 0)
