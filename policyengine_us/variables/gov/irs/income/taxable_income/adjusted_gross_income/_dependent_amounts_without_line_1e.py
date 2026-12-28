from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_gross_income_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.ira.dependent_traditional_ira_deduction import (
    dependent_traditional_ira_deduction_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


def add_with_amounts(person, period, names, amounts):
    """add(person, period, names), with amounts[name] where amounts has one."""
    total = 0
    for name in names:
        total = total + (amounts[name] if name in amounts else person(name, period))
    return total


def dependent_amounts_without_line_1e(person, period, parameters):
    """A tax unit dependent's IRA deduction, taxable Social Security and gross
    income as they are without taxable dependent care benefits (Form 1040
    line 1e), by variable name.

    dependent_gross_income leaves the benefits out. But the stored IRA
    deduction can come out of them, and they can make more Social Security
    taxable. A measure of income that doesn't add the benefits reads these
    amounts, so that it leaves out what comes from the benefits as well.

    An amount that the caller supplied counts as supplied. The others are in
    32 bits, as a variable stores them.
    """

    def stored(name, amount):
        supplied = supplied_amount(person, name, period)
        return np.float32(amount) if supplied is None else supplied

    ira_deduction = "dependent_traditional_ira_deduction"
    amounts = {
        ira_deduction: stored(
            ira_deduction,
            dependent_traditional_ira_deduction_amount(
                person, period, parameters, with_line_1e=False
            ),
        )
    }
    income, deductions = dependent_income_and_deductions(person, period, parameters)
    adjusted_gross_income = income - add_with_amounts(
        person, period, deductions, amounts
    )
    # IRC 86(b)(2)(B): tax-exempt interest is added back.
    modified_agi = stored(
        "dependent_taxable_ss_magi",
        adjusted_gross_income + person("tax_exempt_interest_income", period),
    )
    taxable_social_security = stored(
        "dependent_taxable_social_security",
        dependent_taxable_social_security_amount(
            person, period, parameters, modified_agi
        ),
    )
    amounts["dependent_taxable_social_security"] = taxable_social_security
    amounts["dependent_gross_income"] = stored(
        "dependent_gross_income",
        dependent_gross_income_amount(
            person, period, parameters, taxable_social_security
        ),
    )
    return amounts
