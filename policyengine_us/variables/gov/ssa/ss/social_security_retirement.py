from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
)


class social_security_retirement(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefits"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        def adjust_pia_ratio(pia_ratio):
            if not projection_on(parameters, period):
                return pia_ratio
            # A projected amount already follows the PIA formula. A grown
            # amount has no PIA to infer. Neither takes a stored factor.
            return where(
                person("social_security_retirement_projected_from_data_year", period)
                | person("social_security_retirement_grown_from_data_year", period),
                1,
                pia_ratio,
            )

        return benefit_with_levers(person, period, "retirement", adjust_pia_ratio)
