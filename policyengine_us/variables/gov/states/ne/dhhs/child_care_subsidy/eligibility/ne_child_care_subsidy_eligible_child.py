from policyengine_us.model_api import *


class ne_child_care_subsidy_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska Child Care Subsidy program eligible child"
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=16",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=9",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=11",
    )
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.age_threshold
        # CCDF Plan 2.2.1(c) explicitly declines an age extension based only
        # on court supervision; do not treat that status as special needs.
        age = person("age", period.this_year)
        has_special_needs = person("ne_dhhs_has_special_needs", period.this_year)
        enrolled = person.spm_unit("ne_child_care_subsidy_enrolled", period)
        at_redetermination = person.spm_unit(
            "ne_child_care_subsidy_at_redetermination", period
        )
        continuing = enrolled & ~at_redetermination
        age_eligible = (
            (age < p.base + 1)
            | (continuing & (age < p.enrolled + 1))
            | (has_special_needs & (age < p.special_needs + 1))
        )
        # 392 NAC 2-006 requires one or more adults aged 19 or older, or a minor
        # parent, beside the child. An 18-year-old is a covered child only when
        # someone 19 or older, other than their spouse, is in the unit.
        is_adult = age >= p.special_needs + 1
        lives_with_adult = person.spm_unit.sum(is_adult) > person.marital_unit.sum(
            is_adult
        )
        family_eligible = person("is_child", period.this_year) | lives_with_adult
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        return age_eligible & family_eligible & immigration_eligible
