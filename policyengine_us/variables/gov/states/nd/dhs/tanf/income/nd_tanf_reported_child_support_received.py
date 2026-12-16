from policyengine_us.model_api import *


class nd_tanf_reported_child_support_received(Variable):
    value_type = float
    default_value = -1
    entity = Person
    label = "Reported monthly child support received for North Dakota TANF"
    documentation = "Enter the amount received in the month, including zero when no payment was received. The default of -1 denotes an unreported month."
    unit = USD
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=35"
    defined_for = StateCode.ND
