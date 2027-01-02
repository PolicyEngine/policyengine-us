from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    dependent_line_1e,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


class ira_compensation(Variable):
    value_type = float
    entity = Person
    label = "Compensation for IRA contribution limits"
    unit = USD
    documentation = (
        "Taxable wages, including taxable dependent care benefits (Form 1040 "
        "line 1e), taxable alimony, and net self-employment earnings "
        "less deductible self-employment taxes and self-employed retirement "
        "plan contributions. A net self-employment loss does not reduce wages. "
        "From 2020, compensation also includes a taxable stipend or fellowship "
        "that aids graduate or postdoctoral study (IRC 219(f)(1)). Stipends "
        "have no input of their own, so for someone with one, supply this "
        "variable with all of their compensation, and supply it for everyone "
        "else in the simulation who has compensation. Enter the stipend in "
        "miscellaneous_income as well, so that income counts it. A tax unit "
        "dependent's own IRA deduction uses the amount supplied for that "
        "year. Otherwise, once Form 2441 line 26 is settled, the deduction is "
        "limited to includible compensation, which counts taxable care benefits "
        "and leaves out qualified Medicaid waiver pay excluded from income "
        "(while line 26 remains open, waiver pay and care benefits keep their "
        "previous treatment)."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s219/#f-1",
        "https://www.ecfr.gov/current/title-26/section-1.219-1",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://uscode.house.gov/us/usc/t26/s401/#c-2",
        "https://www.irs.gov/publications/p590a",
        "https://www.irs.gov/pub/irs-pdf/p4491.pdf#page=144",
    )

    def formula(person, period, parameters):
        # tests/test_ira_formula_differential.py runs this body on its own,
        # so it repeats the sum in ira_compensation_without_line_1e and
        # adds line 1e.
        # Disability pay treated as wages before minimum retirement age is
        # compensation (Pub. 4491 (Rev. 10-2025), file page 144). Taxable
        # dependent care benefits (Form 1040 line 1e) are includible pay for
        # services (Treas. Reg. 1.219-1(c)(1)).
        wages = add(
            person,
            period,
            [
                "irs_employment_income",
                "earned_disability_benefits",
                "taxable_dependent_care_benefits",
            ],
        )
        alimony = person("taxable_alimony_income", period)
        self_employment_earnings = (
            add(
                person,
                period,
                [
                    "self_employment_income",
                    "sstb_self_employment_income",
                    "farm_operations_income",
                    "partnership_self_employment_net_earnings",
                ],
            )
            - person("self_employment_tax_ald_person", period)
            - person("self_employed_pension_contribution_ald_person", period)
        )
        return max_(wages, 0) + max_(alimony, 0) + max_(self_employment_earnings, 0)


def ira_compensation_without_line_1e(person, period, excluded_wages=0):
    """IRC 219(f)(1) compensation without Form 1040 line 1e.

    The ira_compensation formula repeats this sum and adds line 1e.
    ``excluded_wages`` are wages that aren't includible in income.
    """
    # Disability pay treated as wages before minimum retirement age is
    # compensation (Pub. 4491 (Rev. 10-2025), file page 144).
    wages = (
        add(person, period, ["irs_employment_income", "earned_disability_benefits"])
        - excluded_wages
    )
    alimony = person("taxable_alimony_income", period)
    self_employment_earnings = (
        add(
            person,
            period,
            [
                "self_employment_income",
                "sstb_self_employment_income",
                "farm_operations_income",
                "partnership_self_employment_net_earnings",
            ],
        )
        - person("self_employment_tax_ald_person", period)
        - person("self_employed_pension_contribution_ald_person", period)
    )
    return max_(wages, 0) + max_(alimony, 0) + max_(self_employment_earnings, 0)


def dependent_ira_compensation(person, period, parameters, with_line_1e=True):
    """IRA compensation for a tax unit dependent's own return.

    A supplied ira_compensation is used as given. Otherwise this is the
    ira_compensation formula less excluded Medicaid waiver pay, with the
    dependent's line 1e read without the filer's filing status.
    The same benefits are in the dependent's gross
    income, and Treas. Reg. 1.219-1(c)(1) counts includible pay for services.
    With with_line_1e=False it leaves line 1e out.
    """
    supplied = supplied_amount(person, "ira_compensation", period)
    if supplied is not None:
        return supplied
    # IRC 131 and Notice 2014-7 exclude qualified waiver pay from income,
    # so it cannot support a deduction under IRC 219(b)(1)(B).
    compensation = ira_compensation_without_line_1e(
        person, period, person("excluded_medicaid_waiver_payments", period)
    )
    if not with_line_1e:
        return compensation
    return compensation + dependent_line_1e(person, period, parameters)
