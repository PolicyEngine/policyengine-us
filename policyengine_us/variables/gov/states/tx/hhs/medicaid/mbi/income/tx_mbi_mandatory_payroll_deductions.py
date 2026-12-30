from policyengine_us.model_api import *


class tx_mbi_mandatory_payroll_deductions(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In mandatory payroll deductions including FICA, federal income tax and mandatory retirement withholding"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-7100-post-eligibility-premium-budgets",
    )

    # Use employee FICA in the absence of a pay stub. Actual federal
    # withholding can differ from the household's annual income tax.
    def formula(person, period, parameters):
        return default_withholding(person, period)


def default_withholding(person, period):
    return add(
        person, period, ["employee_social_security_tax", "employee_medicare_tax"]
    )


def current_withholding(person, period):
    amount = person("tx_mbi_mandatory_payroll_deductions", period)
    entered = person("tx_mbi_mandatory_payroll_deductions_entered", period)
    if not entered.any():
        return amount
    return where(entered, amount, default_withholding(person, period))
