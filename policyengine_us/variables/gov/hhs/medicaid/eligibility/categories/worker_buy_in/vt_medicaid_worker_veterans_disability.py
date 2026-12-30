from policyengine_us.model_api import *


class vt_medicaid_worker_veterans_disability(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = "Vermont worker disability portion of veterans benefits"
    definition_period = MONTH
    documentation = (
        "Enter the monthly disability portion of veterans benefits, excluding "
        "other veterans payments. This applies only to the second worker "
        "income test."
    )
    reference = "https://legislature.vermont.gov/statutes/section/33/019/01902"
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        return 0
