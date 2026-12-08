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
    documentation = "Monthly primary insurance amount at the record's data-year eligibility cohort, before COLAs, implied by the data-year reported amount and claiming factor. The amount is read as twelve full months at the data year's benefit level, so a record whose entitlement began during the data year, or whose benefits the earnings test withheld, gets a value below its PIA. Zero for records outside the data-year projection, and unless gov.simulation.project_reported_social_security_retirement is true."
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/415#a_1_B",
        "https://www.law.cornell.edu/uscode/text/42/415#i",
        "https://www.law.cornell.edu/uscode/text/42/402#q",
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count)
        return project_reported_retirement(person, period, parameters)[1]
