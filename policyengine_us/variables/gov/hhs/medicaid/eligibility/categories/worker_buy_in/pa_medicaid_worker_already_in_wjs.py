from policyengine_us.model_api import *


class pa_medicaid_worker_already_in_wjs(Variable):
    entity = Person
    value_type = bool
    label = "Pennsylvania worker already enrolled in Workers with Job Success"
    definition_period = MONTH
    reference = "https://www.pa.gov/agencies/dhs/resources/medicaid/medicaid-workers-disabilities"
    defined_for = StateCode.PA
