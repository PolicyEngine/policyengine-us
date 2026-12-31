from policyengine_us.model_api import *


class is_ssi_aged(Variable):
    value_type = bool
    entity = Person
    label = "Is aged for SSI"
    definition_period = YEAR
    documentation = (
        "True for the entire year the person turns 65 and subsequent years. "
        "When social_security_birth_month is supplied, is_ssi_eligible applies "
        "the age test by month for individual age-based claims."
    )

    def formula(person, period, parameters):
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        return person("age", period) >= aged_threshold
