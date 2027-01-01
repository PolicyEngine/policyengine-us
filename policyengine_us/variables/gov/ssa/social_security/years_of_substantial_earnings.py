from policyengine_us.model_api import *


class years_of_substantial_earnings(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Years of substantial Social Security covered earnings"
    documentation = (
        "Years with covered earnings at or above the Social Security "
        "substantial earnings amount (years of coverage), used by the "
        "Windfall Elimination Provision. It defaults to 0, so a worker with "
        "a noncovered pension and no supplied value gets the 40% first "
        "factor."
    )
    unit = "year"
    default_value = 0
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0300605362"
