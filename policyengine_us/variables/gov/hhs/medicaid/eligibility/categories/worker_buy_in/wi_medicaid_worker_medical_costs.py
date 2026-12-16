from policyengine_us.model_api import *


class wi_medicaid_worker_medical_costs(Variable):
    entity = Person
    value_type = float
    label = "Wisconsin allowable out-of-pocket costs for the Medicaid Purchase Plan"
    definition_period = MONTH
    unit = USD
    reference = "https://www.dhs.wisconsin.gov/medicaid/medicaid-purchase-plan.htm"
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        return 0
