from policyengine_us.model_api import *


class wi_medicaid_worker_special_disregard(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WI
    label = "Wisconsin MAPP verified additional disability income disregard"
    documentation = (
        "Report the worker's verified Section 503 or disabled adult child "
        "disregard remaining after the temporary Social Security COLA "
        "exclusion. It reduces eligibility income only, never premium income."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.4.htm",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.5.htm",
    )
