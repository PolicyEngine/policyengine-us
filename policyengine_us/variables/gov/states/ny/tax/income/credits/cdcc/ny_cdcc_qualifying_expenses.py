from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.cdcc.ny_cdcc_max import (
    ny_childcare_expenses,
)
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    earnings_before_se_tax_deduction,
)


class ny_cdcc_qualifying_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York child and dependent care credit qualifying expenses"
    documentation = (
        "Care expenses limited by the per-family cap and each spouse's "
        "gross wages and net business income before the federal deduction "
        "for self-employment tax. Business income here is Schedule C income. "
        "Farm and partnership self-employment income is left out."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # (c-2)(2)(C), (D)
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.cdcc.decoupled
        # (D)(i) care for qualifying individuals; childcare_expenses already
        # nets out government child care subsidies. (D)(ii)(a) excludes amounts
        # paid from a dependent care account.
        care = ny_childcare_expenses(tax_unit, period) + add(
            tax_unit, period, ["care_expenses"]
        )
        account = add(tax_unit, period, ["dependent_care_employer_benefits"])
        expenses = max_(care - account, 0)
        # (D)(iii) caps expenses by the number of qualifying individuals and at
        # earned income, the lesser of each spouse's on a joint return. Unlike
        # IRC 21(d)(2), 606(c-2) deems no earned income for a student or
        # incapacitated spouse.
        cap = p.expense_cap.calc(tax_unit("count_cdcc_eligible", period))
        # Tax Law 606(c-2)(2)(C): "Earned income" shall mean the wages,
        # salaries, tips and other employee compensation, and those items
        # of gross income which are includible in the computation of net
        # earnings from self-employment.
        # Count gross wages and net business profit without the IRC 164(f)
        # deduction. Business losses offset wages before the zero floor.
        # The words "items of gross income" could also mean receipts before
        # business expenses. The model has no input for receipts.
        person = tax_unit.members
        earned = max_(0, earnings_before_se_tax_deduction(person, period))
        head_earned = tax_unit.sum(earned * person("is_tax_unit_head", period))
        spouse_earned = tax_unit.sum(earned * person("is_tax_unit_spouse", period))
        earned = where(
            tax_unit("tax_unit_is_joint", period),
            min_(head_earned, spouse_earned),
            head_earned,
        )
        return min_(expenses, min_(cap, earned))
