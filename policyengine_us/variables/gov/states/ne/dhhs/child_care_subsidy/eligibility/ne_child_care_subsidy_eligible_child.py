from policyengine_us.model_api import *


class ne_child_care_subsidy_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska Child Care Subsidy program eligible child"
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=16",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=9",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=11",
    )
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        age_eligible = person("ne_child_care_subsidy_age_eligible", period)
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        return age_eligible & immigration_eligible
