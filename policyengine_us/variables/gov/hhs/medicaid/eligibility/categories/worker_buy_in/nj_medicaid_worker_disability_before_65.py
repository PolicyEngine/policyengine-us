from policyengine_us.model_api import *


class nj_medicaid_worker_disability_before_65(Variable):
    entity = Person
    value_type = bool
    label = (
        "New Jersey worker received a qualifying disability determination before age 65"
    )
    definition_period = MONTH
    reference = "https://www.nj.gov/humanservices/dds/programs/njworkability/"
    defined_for = StateCode.NJ
