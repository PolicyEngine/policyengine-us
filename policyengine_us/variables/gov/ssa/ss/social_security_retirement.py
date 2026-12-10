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
        def adjust_pia_ratio(pia_ratio):
            if not parameters(
                period
            ).gov.simulation.project_reported_social_security_retirement:
                return pia_ratio
            # A projected base already applies the PIA formula path, and a
            # grown one has no public amount to infer a factor from in every
            # form, so a stored factor applies to neither.
            projected = person(
                "social_security_retirement_projected_from_data_year", period
            )
            grown = person("social_security_retirement_grown_from_data_year", period)
            return where(projected | grown, 1, pia_ratio)

        return benefit_with_levers(person, period, "retirement", adjust_pia_ratio)
