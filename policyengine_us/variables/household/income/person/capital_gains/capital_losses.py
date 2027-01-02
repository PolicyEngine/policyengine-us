from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    person_schedule_d_gains,
)


class capital_losses(Variable):
    value_type = float
    entity = Person
    label = "Capital losses (expressed as a non-negative number)"
    unit = USD
    documentation = "Losses from transactions involving property."
    definition_period = YEAR

    def formula(person, period, parameters):
        return max_(0, -person_schedule_d_gains(person, period))
