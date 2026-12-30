from policyengine_us.model_api import *


class medicaid_worker_buy_in_medically_improved(Variable):
    entity = Person
    value_type = bool
    label = "Verified medical improvement following basic Medicaid worker coverage"
    definition_period = MONTH
    documentation = (
        "Report the agency determination of a continuing severe impairment "
        "and required prior basic participation. For Indiana MEDWorks, the "
        "medical review team must approve the transition from basic coverage "
        "to the medically improved category (MADI). For Ohio, the basic "
        "coverage must be in the preceding month."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396d#v",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-7",
    )

    def formula(person, period, parameters):
        return False
