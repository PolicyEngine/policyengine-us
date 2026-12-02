from policyengine_us.model_api import *


class ak_atap_prior_earnings_months(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "Established count of prior Alaska ATAP earnings months"
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    documentation = (
        "Supply the case record's count of qualifying months before this "
        "month. Zero is a known count; the default derives the count from "
        "monthly history. This input does not establish recent receipt."
    )

    def formula(person, period, parameters):
        # A count is specific to its as-of month.
        return person.filled_array(-1, dtype=int)
