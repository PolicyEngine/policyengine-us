from policyengine_us.model_api import *


class ga_medicaid_worker_approved_account(Variable):
    entity = Person
    value_type = float
    label = "Georgia approved segregated worker savings included in reported resources"
    definition_period = MONTH
    unit = USD
    reference = "https://medicaid.georgia.gov/document/document/posted-state-georgiamedicaid-state-plan-final0/download#page=292"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        return 0
