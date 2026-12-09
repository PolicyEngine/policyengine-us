from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
)


class social_security_retirement(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefits"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        pia_ratio = person("social_security_retirement_pia_ratio_factor", period)
        if parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            # A projected base already applies the PIA formula path.
            pia_ratio = where(
                person("social_security_retirement_projected_from_data_year", period),
                1,
                pia_ratio,
            )
        return benefit_with_levers(person, period, "retirement", pia_ratio)
