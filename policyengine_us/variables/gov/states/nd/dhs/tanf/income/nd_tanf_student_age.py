from policyengine_us.model_api import *


class nd_tanf_student_age(Variable):
    value_type = float
    default_value = -1
    entity = Person
    label = "Age for the North Dakota TANF student earnings exclusion"
    documentation = "Age in the benefit month. Use the new age starting in the birthday month. The exclusion uses the annual age when this input is unreported."
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_15_30.htm"
    defined_for = StateCode.ND
