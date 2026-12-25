from policyengine_us.model_api import *


class has_als(Variable):
    value_type = bool
    entity = Person
    label = "Has amyotrophic lateral sclerosis (ALS)"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether the person has amyotrophic lateral sclerosis. A person with "
        "ALS who is entitled to Social Security disability benefits is "
        "entitled to Medicare without the 24-month waiting period."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/426#h"
