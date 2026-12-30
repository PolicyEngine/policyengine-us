from policyengine_us.model_api import *


class ny_mbi_wpd_gross_pay_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly New York MBI-WPD gross pay explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant value."
