from policyengine_us.model_api import *


class ny_mbi_wpd_hours_worked_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly New York MBI-WPD hours worked explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant value."
