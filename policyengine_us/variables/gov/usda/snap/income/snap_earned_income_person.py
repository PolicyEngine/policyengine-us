from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    add_in_snap_dollars,
)


class snap_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP earned income per person"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)(A)",
    )
    unit = USD
    defined_for = "snap_countable_earner"

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.income.sources
        return add_in_snap_dollars(person, period, p.earned)
