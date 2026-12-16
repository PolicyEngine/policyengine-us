from policyengine_us.model_api import *


class medicaid_worker_buy_in_medically_improved(Variable):
    entity = Person
    value_type = bool
    label = "Verified medical improvement following basic Medicaid worker coverage"
    definition_period = MONTH
    documentation = "Report the agency determination of a continuing severe impairment and required prior basic participation. For Ohio, the basic coverage must be in the preceding month."
    reference = "https://www.law.cornell.edu/uscode/text/42/1396d#v"

    def formula(person, period, parameters):
        return False
