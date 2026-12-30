from policyengine_us.model_api import *


class co_famli_employer_pickup(Variable):
    value_type = float
    entity = Person
    label = "Colorado FAMLI employee premium paid by the employer"
    documentation = (
        "Colorado treats the employer as electing to pay the undeducted "
        "employee share. It is federal taxable compensation from 2025 "
        "and counts as federal payroll wages from 2026."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12341&fileName=7%20CCR%201107-1#page=8",
        "https://www.irs.gov/pub/irs-drop/rr-25-04.pdf#page=28",
        "https://www.irs.gov/pub/irs-drop/n-26-06.pdf#page=2",
    )

    def formula_2025_01_01(person, period, parameters):
        rate = parameters(period).gov.states.co.tax.payroll.famli.employee_rate
        wages = person("co_famli_taxable_wages", period)
        deducted = person("state_payroll_premium_deduction_share", period)
        return rate * wages * (1 - deducted)
