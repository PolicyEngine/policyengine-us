from policyengine_us.model_api import *


class pa_medicaid_worker_prior_months(Variable):
    entity = Person
    value_type = int
    label = "Consecutive months of Pennsylvania MAWD participation before this month"
    definition_period = MONTH
    reference = "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-workers-disabilities"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        return 0
