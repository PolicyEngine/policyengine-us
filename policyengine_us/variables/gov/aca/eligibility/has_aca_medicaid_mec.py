from policyengine_us.model_api import *


class has_aca_medicaid_mec(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Enrolled in Medicaid that counts as ACA minimum essential coverage"
    reference = "https://www.law.cornell.edu/cfr/text/26/1.5000A-2#b"

    def formula(person, period, parameters):
        enrolled = person("medicaid_enrolled", period)
        return enrolled & ~person("medicaid_medically_needy_non_mec", period)
