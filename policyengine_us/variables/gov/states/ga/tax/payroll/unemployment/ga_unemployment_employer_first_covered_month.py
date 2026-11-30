from policyengine_us.model_api import *


class ga_unemployment_employer_first_covered_month(Variable):
    value_type = int
    entity = Person
    label = "Month when Georgia unemployment insurance first covered the employer"
    documentation = (
        "Calendar month (1–12) in which the employer first became covered by "
        "Georgia unemployment insurance in the modeled year. January is the "
        "default and also represents employers covered before the modeled year."
    )
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 1
