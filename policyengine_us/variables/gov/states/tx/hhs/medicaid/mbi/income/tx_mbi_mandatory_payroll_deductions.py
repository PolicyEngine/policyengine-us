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

    # Federal withholding and mandatory retirement contributions need a pay
    # stub. Enter the full amount when it is known.
    adds = ["employee_social_security_tax", "employee_medicare_tax"]
