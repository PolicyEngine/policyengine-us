from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    project_reported_retirement,
)


class social_security_retirement_data_year_pia(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement data-year PIA equivalent"
    unit = USD
    documentation = "Monthly primary insurance amount at the record's data-year eligibility cohort, before COLAs, implied by the data-year reported amount and claiming factor. Zero for records outside the data-year projection, and unless gov.simulation.project_reported_social_security_retirement is true."

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count)
        return project_reported_retirement(person, period, parameters)[1]
