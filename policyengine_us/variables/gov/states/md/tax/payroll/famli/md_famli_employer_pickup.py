from policyengine_us.model_api import *


def md_famli_undeducted_share(person, period):
    """Share of the employee contribution that each worker's employer pays.

    Zero outside Maryland. employer_payroll_tax_fixed_employer_cost_change
    reads this too.
    """
    is_md = person.household("state_code", period) == StateCode.MD
    return is_md * (1 - person("state_payroll_premium_deduction_share", period))


class md_famli_employer_pickup(Variable):
    value_type = float
    entity = Person
    label = "Maryland FAMLI employee contribution paid by the employer"
    documentation = (
        "The part of the required Maryland employee contribution paid from "
        "the employer's funds. It is additional federal taxable compensation "
        "and counts toward the employee's state income tax deduction."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/09.42.02.05",
        "https://www.irs.gov/pub/irs-drop/rr-25-04.pdf#page=28",
        "https://www.irs.gov/pub/irs-drop/n-26-06.pdf#page=2",
    )

    def formula_2027_01_01(person, period, parameters):
        share = md_famli_undeducted_share(person, period)
        if not np.any(share > 0):
            return 0
        p = parameters(period).gov.states.md.tax.payroll.famli
        return (
            share
            * p.total_rate
            * p.employee_share
            * person("md_famli_taxable_wages", period)
        )
