from policyengine_us.model_api import *


class mo_medicaid_worker_dental_optical_premiums(Variable):
    entity = Person
    value_type = float
    label = "Missouri Ticket to Work monthly dental and optical insurance premiums"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MO
    documentation = "Report separately from all other health insurance premiums."
    reference = "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0855-000-00/0855-005-00/0855-005-40/"

    def formula(person, period, parameters):
        return 0
