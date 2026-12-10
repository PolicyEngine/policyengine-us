from policyengine_us.model_api import *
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
        "also one for records projected from their data year, whose projected "
        "amount already follows the PIA formula path, and for records grown "
        "from their data year by the average retired-worker benefit, whose "
        "public amount, if any, the inference would read: a record stored only "
        "in data-year form has none, so the factor would depend on the form "
        "a dataset stores. The inference does not run for either; a factor "
        "stored for such a record does not apply to its benefit either."
    )

    def formula(person, period, parameters):
        rows = None
        if parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            from_data_year = person(
                "social_security_retirement_projected_from_data_year", period
            ) | person("social_security_retirement_grown_from_data_year", period)
            if np.any(from_data_year):
                rows = ~from_data_year
        return reported_pia_ratio_output(
            person, period, parameters, "retirement", "factor", rows=rows
        )
