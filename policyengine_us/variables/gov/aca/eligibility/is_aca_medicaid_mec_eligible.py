from policyengine_us.model_api import *


class is_aca_medicaid_mec_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible for Medicaid that counts as ACA minimum essential coverage"
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-2#c_2"

    def formula(person, period, parameters):
        eligible = person("is_medicaid_eligible", period)
        return eligible & ~person("medicaid_medically_needy_non_mec", period)
