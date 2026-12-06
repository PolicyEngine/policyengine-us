from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class ut_ccap_provider_charge_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Individual provider charge supplied for this child"

    def formula(person, period, parameters):
        return has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period
        )
