from policyengine_us.model_api import *


class census_survey_age(Variable):
    value_type = int
    entity = Person
    label = "Age at the Census survey interview for this income year"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Age at the Current Population Survey's Annual Social and Economic "
        "Supplement interview in the year after the income year. Census uses "
        "this age to decide whether retirement account distributions count "
        "as money income. Supply it for the income year when it is known; "
        "-1, the default, means it is unknown, and the model then uses age "
        "in the income year. Age supplied for the following year is not read "
        "as survey age, and a survey age supplied for one income year does not "
        "carry into another."
    )
    reference = (
        # Page 43 gives the age-58 split of distribution amounts.
        "https://www2.census.gov/programs-surveys/cps/datasets/2019/march/06_ASEC_2019-Data_Dictionary_Full.pdf#page=43",
        "https://www.census.gov/programs-surveys/cps/technical-documentation/subject-definitions.html",
    )

    def formula(person, period, parameters):
        # A formula stops policyengine-core from carrying an input from one
        # year into another, as it does for variables without one: a survey
        # age belongs to one income year. Supplied values override it.
        return np.full(person.count, -1)
