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
        "Use age in the following survey year when available and age in the "
        "income year otherwise. Distributions are assumed net of rollovers."
    )
    reference = (
        # Pages 57 and 58 define the distribution amounts by age.
        "https://www2.census.gov/programs-surveys/cps/datasets/2026/march/asec2026_ddl_pub_full.pdf#page=57",
        "https://www2.census.gov/programs-surveys/cps/datasets/2019/march/06_ASEC_2019-Data_Dictionary_Full.pdf#page=43",
        "https://www.census.gov/programs-surveys/cps/technical-documentation/subject-definitions.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.household
        survey_age = person("age", period.offset(1))
        # A partially supplied survey-year age array fills missing people
        # with the default age, which is below the survey cutoff.
        default_age = person.entity.get_variable("age").default_value
        age = where(survey_age == default_age, person("age", period), survey_age)
        counted = age >= p.census_retirement_distributions_minimum_age
        return counted * person("retirement_distributions", period)
