from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    truncate_monthly_amount,
)


class ga_tanf_managed_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Net rent treated as earnings for Georgia TANF"
    unit = USD
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1540/"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        # Section 1540 requires at least 20 hours of active management per week.
        hours = person("ga_tanf_rental_management_hours", period)
        rent = truncate_monthly_amount(person("rental_income", period))
        return where(hours >= 20, max_(0, rent), 0)
