from policyengine_us.model_api import *


class strike_benefits_in_kind(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Strike benefits received in kind"
    documentation = (
        "Fair market value of goods included in strike_benefits. Enter only "
        "the noncash portion, regardless of whether it is a tax-exempt gift."
    )
    reference = "https://www.law.cornell.edu/cfr/text/7/273.9#c_1"
