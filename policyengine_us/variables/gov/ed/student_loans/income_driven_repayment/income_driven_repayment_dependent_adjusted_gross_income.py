from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)


class income_driven_repayment_dependent_adjusted_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Income-driven repayment adjusted gross income of a tax dependent"
    unit = USD
    documentation = (
        "Own income of a borrower whom another taxpayer claims as a dependent. "
        "It sets that borrower's payment under the Repayment Assistance Plan "
        "and the Income-Based Repayment, SAVE, Pay As You Earn and "
        "Income-Contingent Repayment plans. The law counts the borrower's "
        "income, and a spouse's on a joint return, not the income of the "
        "taxpayer who claims the borrower: 20 U.S.C. 1087e(q)(4)(A) for the "
        "Repayment Assistance Plan, and 34 CFR 685.209(b)(10) and (e)(1) for "
        "all five plans. Under 685.209(b)(10), income is the borrower's "
        "adjusted gross income as reported to the IRS or, without that, an "
        "amount based on alternative documentation of all forms of taxable "
        "income. The model does not compute a dependent's own return, so "
        "this approximates the adjusted gross income on it: gross income with "
        "business, farm and rental losses netted against other income up to "
        "the IRC 461(l) limit, net capital losses deducted up to the IRC "
        "1211(b) limit, and Social "
        "Security counted where it is taxable on the dependent's own return "
        "(dependent_taxable_social_security), less the above-the-line "
        "deductions the model attributes to one person, such as half of "
        "self-employment tax and a traditional IRA deduction. Deductions the "
        "model records only for the tax unit, such as health savings account "
        "contributions, are not subtracted, and unemployment compensation "
        "counts in full, including the part excluded in 2020. An explicit "
        "input "
        "overrides it, such as the adjusted gross income on the dependent's "
        "own most recent return. It is zero for the head and spouse of a tax "
        "unit, whose payments use income_driven_repayment_adjusted_gross_income "
        "instead."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087e#q_4_A",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(b)(10)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(1)(i)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(1)(ii)",
        "https://www.law.cornell.edu/uscode/text/26/62#a",
        "https://www.law.cornell.edu/uscode/text/26/461#l",
        "https://www.law.cornell.edu/uscode/text/26/1211#b",
    )

    def formula(person, period, parameters):
        # The dependent's own-return income, with business losses within the
        # IRC 461(l) limit and capital losses within the IRC 1211(b) limit
        # netted, and the above-the-line
        # deductions the model attributes to them. The helper leaves out the
        # deductions that IRC 86(b)(2) adds back for modified adjusted gross
        # income; none is in its person-level list, and a dependent cannot
        # deduct student loan interest (IRC 221(c)), so the list is the same
        # for adjusted gross income.
        income, deductions = dependent_income_and_deductions(person, period, parameters)
        taxable_social_security = person("dependent_taxable_social_security", period)
        return income + taxable_social_security - add(person, period, deductions)
