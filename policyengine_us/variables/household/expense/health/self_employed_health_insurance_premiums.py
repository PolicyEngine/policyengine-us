from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_earned_incomes,
)


class self_employed_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "Self-employed health insurance premiums"
    unit = USD
    documentation = (
        "Form 7206 line 1 takes the person's total health_insurance_premiums "
        "or, if zero, the Medicare Part B premium they report paying, up to "
        "the earned income of their own business or farm. The model omits the "
        "calculated Part B premium because it depends on this deduction "
        "through adjusted gross income. A spouse's Medicare premium counts "
        "only if entered on the self-employed person who pays it. "
        "The model excludes pretax payroll "
        "deductions and employer-paid premiums, except eligible payments or "
        "reimbursements from the person's own partnership or S corporation "
        "in which they own more than 2% (Notice 2008-1 for S corporations; "
        "the Form 7206 instructions for partners). Enter those "
        "payments in health_insurance_premiums, without recording them as "
        "employer contributions of SOME or ALL. Pretax payroll payments "
        "belong only in pre_tax_health_insurance_premiums; the pretax and "
        "non-pretax sets remain disjoint. The model excludes premiums when "
        "self_employed_health_insurance_employer_plan_eligible holds. That "
        "variable documents the annual coverage assumptions and the "
        "own-business coverage flags that still trigger the model's bar. "
        "Congress disallows a deduction for the part of Marketplace "
        "premiums the premium tax credit pays under 26 U.S.C. 280C(g). "
        "The model takes premiums as supplied and does not net the credit "
        "it calculates out of them. Calculating the credit depends on AGI "
        "and this deduction (policyengine-us #10124)."
    )
    definition_period = YEAR
    defined_for = "is_self_employed"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s162/#l",
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",  # Line 1
        # Plans established under a partnership or an S corporation
        "https://www.irs.gov/pub/irs-prior/i7206--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-wd/1228037.pdf",
        # PDF pages 3-4
        "https://www.irs.gov/pub/irs-drop/n-08-01.pdf#page=3",
    )

    def formula(person, period, parameters):
        total = person("health_insurance_premiums", period)
        # A Medicare Part B premium counts like any other premium (IRS Chief
        # Counsel Advice 201228037). A sole proprietor or farmer pays it
        # directly. A partner's or shareholder's business has to pay or
        # reimburse it, and that amount belongs in health_insurance_premiums.
        schedule_c, farm, _, _ = form_7206_earned_incomes(person, period, parameters)
        part_b = person("medicare_part_b_premiums_reported", period)
        counted_part_b = max_(min_(part_b, max_(schedule_c, farm)), 0)
        # A person's own total already holds the Part B premium.
        premiums = where(total == 0, counted_part_b, total)
        employer_plan_eligible = person(
            "self_employed_health_insurance_employer_plan_eligible", period
        )
        return where(employer_plan_eligible, 0, premiums)
