from policyengine_us.model_api import *


class md_employer_famli_contribution(Variable):
    value_type = float
    entity = Person
    label = "Maryland employer FAMLI contribution"
    documentation = (
        "Employer-side Maryland Family and Medical Leave Insurance "
        "contribution. Employers of any size pay the employee share they "
        "do not deduct. Employers with at least 15 employees also pay their "
        "own share. One annual employer_headcount approximates the size test "
        "in COMAR 09.42.02.06."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8.3-601&enactments=false",
        "https://regs.maryland.gov/us/md/exec/comar/09.42.02.06",
        "https://regs.maryland.gov/us/md/exec/comar/09.42.02.07",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.tax.payroll.famli
        liable = person("employer_headcount", period) >= p.employer_headcount_threshold
        taxable_wages = person("md_famli_taxable_wages", period)
        deducted = person("state_payroll_premium_deduction_share", period)
        employer_share = where(liable, 1 - p.employee_share, 0)
        return (
            p.total_rate
            * taxable_wages
            * (employer_share + (1 - deducted) * p.employee_share)
        )
