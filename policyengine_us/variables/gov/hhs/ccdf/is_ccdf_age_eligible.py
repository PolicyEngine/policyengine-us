from policyengine_us.model_api import *


class is_ccdf_age_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Age eligibility for CCDF"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/9858n#4_A",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(1)(i)",
    )

    def formula(person, period, parameters):
        age = person("age", period)
        age_limit = parameters(period).gov.hhs.ccdf.age_limit
        return age < age_limit
