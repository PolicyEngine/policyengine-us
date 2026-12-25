from policyengine_us.model_api import *


class nd_tanf_child_support_received(Variable):
    value_type = float
    entity = Person
    label = "Child support received for North Dakota TANF"
    documentation = (
        "Child support the person received in the month. Enter actual receipts "
        "when known. Otherwise it is the monthly share of annual child support."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=35"

    def formula(person, period, parameters):
        return max_(person("child_support_received", period), 0)
