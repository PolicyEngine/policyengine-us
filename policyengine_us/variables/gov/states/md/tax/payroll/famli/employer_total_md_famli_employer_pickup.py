from policyengine_us.model_api import *


class employer_total_md_famli_employer_pickup(Variable):
    value_type = float
    entity = Person
    label = "Employer total Maryland FAMLI employee contributions paid by the employer"
    documentation = (
        "The part of its employees' required Maryland FAMLI contributions that "
        "the employer pays from its own funds, from aggregate employer inputs. "
        "Federal law counts it as the employees' wages, so "
        "employer_total_payroll_tax_gross_wages includes it, and "
        "employer_total_cost_of_employment counts it once."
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
        p = parameters(period).gov.states.md.tax.payroll.famli
        share = 1 - person("state_payroll_premium_deduction_share", period)
        taxable_wages = max_(person("employer_total_md_famli_taxable_wages", period), 0)
        return share * p.total_rate * p.employee_share * taxable_wages
