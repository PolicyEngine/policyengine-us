from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class wy_power_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming POWER student earnings are exempt"
    definition_period = MONTH
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=25",
        "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715",
    )
    documentation = (
        "A dependent full-time high school student under 18 who lives with a "
        "caretaker relative and is not a parent qualifies. The default infers "
        "care from a named co-resident parent and uses the annual secondary "
        "school and full-time student inputs. Set this flag for the "
        "month when those inputs miss the facts, such as care by a nonparent "
        "relative, a parent who does not provide care, a change in attendance "
        "or parenthood."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        lives_with_caretaker = (first >= 0) | (second >= 0)
        full_time_high_school = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        return (
            (person("monthly_age", period) < 18)
            & full_time_high_school
            & ~person("is_parent", year)
            & lives_with_caretaker
        )
