from policyengine_us.model_api import *


class tx_mbi_mandatory_payroll_deductions_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly Texas Medicaid Buy-In mandatory deductions explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant amount."
