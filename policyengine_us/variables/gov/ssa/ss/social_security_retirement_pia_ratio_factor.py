from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security.population import reported_pia_ratio_output


class social_security_retirement_pia_ratio_factor(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Social Security retirement PIA ratio factor"
    documentation = (
        "Eligibility-year reformed-to-baseline PIA ratio for the reported source. "
        "Calculated sources bypass this factor. Unsupported or unmodeled records "
        "remain at one and expose separate diagnostic indicators. With "
        "gov.simulation.project_reported_social_security_retirement on, it is "
        "also one for records projected or grown from their data year. "
        "The lever skips inference for both. The retirement formula also "
        "ignores a stored factor for either."
    )

    def formula(person, period, parameters):
        rows = None
        if projection_on(parameters, period):
            projected = person(
                "social_security_retirement_projected_from_data_year", period
            )
            grown = person("social_security_retirement_grown_from_data_year", period)
            if np.any(projected | grown):
                rows = ~(projected | grown)
        return reported_pia_ratio_output(
            person, period, parameters, "retirement", "factor", rows=rows
        )
