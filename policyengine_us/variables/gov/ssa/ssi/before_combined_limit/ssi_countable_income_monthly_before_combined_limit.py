from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    before_combined_limit,
)


class ssi_countable_income_monthly_before_combined_limit(Variable):
    value_type = float
    entity = Person
    label = "Monthly SSI countable income before the combined coverage limit"
    documentation = (
        "ssi_countable_income_monthly as it would be without the $30 limit that depends on private "
        "insurance. State supplements read it. It equals ssi_countable_income_monthly for everyone else."
    )
    unit = USD
    definition_period = MONTH
    # C.6 and F.4.
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500520011"

    def formula(person, period, parameters):
        return before_combined_limit(person, period, "ssi_countable_income_monthly")
