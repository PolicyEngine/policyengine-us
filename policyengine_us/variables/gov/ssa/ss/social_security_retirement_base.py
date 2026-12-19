from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    check_data_year_only_projected,
    check_switch_off_inputs,
)
from policyengine_us.tools.social_security.stage1_gate import (
    projection_on,
    stores_data_year_input,
)
from policyengine_us.tools.social_security_benefit_levers import (
    selected_reported_benefit,
)


class social_security_retirement_base(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Selected Social Security retirement benefit base"

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            if stores_data_year_input(person.simulation):
                check_switch_off_inputs(person, period)
            return selected_reported_benefit(person, period, "retirement")
        base = selected_reported_benefit(person, period, "retirement")
        projected = person(
            "social_security_retirement_projected_from_data_year", period
        )
        grown = person("social_security_retirement_grown_from_data_year", period)
        check_data_year_only_projected(person, period, projected | grown)
        return where(
            projected,
            person("social_security_retirement_projected", period),
            where(grown, person("social_security_retirement_grown", period), base),
        )
