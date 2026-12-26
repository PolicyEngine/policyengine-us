from policyengine_us.model_api import *


class capped_va_educational_assistance_cash(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Reported VA education cash included in educational assistance"
    unit = USD

    def formula(person, period, parameters):
        education = person("educational_assistance", period)
        va_cash = person("va_educational_assistance_cash", period)
        return max_(0, min_(education, va_cash))
