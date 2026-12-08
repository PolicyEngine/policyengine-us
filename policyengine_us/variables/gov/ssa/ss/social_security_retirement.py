from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    SocialSecurityBenefitSource,
)


class social_security_retirement(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefits"
    unit = USD
    documentation = "Selected source with applicable benefit levers; an explicit public input is a final override."

    def formula(person, period, parameters):
        base = person("social_security_retirement_base", period)
        reported = (
            person("social_security_retirement_source", period)
            == SocialSecurityBenefitSource.reported
        )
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
        reported_benefit = (
            base
            * where(
                reported,
                person("social_security_retirement_joint_cola_factor", period)
                * pia_ratio,
                1,
            )
            * person("social_security_across_the_board_factor", period)
            * person("social_security_retirement_payable_factor", period)
        )
        # The calculator applies the complete payment policy before its
        # earnings test. Its public route must not repeat any of those factors.
        return where(reported, reported_benefit, base)
