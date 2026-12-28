from policyengine_us.model_api import *


class in_ssp_rcap_pays_excess(Variable):
    value_type = bool
    entity = Person
    label = (
        "Indiana RCAP recipient elects to pay the full income excess to the facility"
    )
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://openindianalaw.org/code/12-10-6-4"
