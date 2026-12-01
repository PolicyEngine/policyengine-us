from policyengine_us.model_api import *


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
        share = 1 - person("state_payroll_premium_deduction_share", period)
        is_md = person.household("state_code", period) == StateCode.MD
        if not np.any(is_md & (share > 0)):
            return 0
        p = parameters(period).gov.states.md.tax.payroll.famli
        return (
            share
            * p.total_rate
            * p.employee_share
            * person("md_famli_taxable_wages", period)
        )
