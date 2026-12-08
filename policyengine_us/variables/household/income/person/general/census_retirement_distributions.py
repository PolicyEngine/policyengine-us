from policyengine_us.model_api import *


class census_retirement_distributions(Variable):
    value_type = float
    entity = Person
    label = "Census money income retirement account distributions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Distributions from retirement accounts that the Census Bureau counts "
        "as money income. Since the redesigned processing system the Current "
        "Population Survey introduced in 2019, which covers 2018 income, the "
        "survey leaves distributions to people under 58 out of total income. "
        "The age test uses census_survey_age, the age at the survey "
        "interview, when it is supplied, and age in the income year "
        "otherwise. Distributions are assumed net of rollovers."
    )
    reference = (
        # Pages 57 and 58 define the distribution amounts by age.
        "https://www2.census.gov/programs-surveys/cps/datasets/2026/march/asec2026_ddl_pub_full.pdf#page=57",
        "https://www2.census.gov/programs-surveys/cps/datasets/2019/march/06_ASEC_2019-Data_Dictionary_Full.pdf#page=43",
        "https://www.census.gov/programs-surveys/cps/technical-documentation/subject-definitions.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.household
        # census_survey_age is -1 when the survey age is unknown.
        survey_age = person("census_survey_age", period)
        age = where(survey_age >= 0, survey_age, person("age", period))
        counted = age >= p.census_retirement_distributions_minimum_age
        return counted * person("retirement_distributions", period)
