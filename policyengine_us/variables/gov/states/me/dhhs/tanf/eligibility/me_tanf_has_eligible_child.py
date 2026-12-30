from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    reported_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class me_tanf_has_eligible_child(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF unit meets child age and attendance requirements"
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3",
        # Rule 118A, chapter II, E(1): a child lives with a specified relative.
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=83",
    )
    defined_for = StateCode.ME

    def formula_1997_06_12(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        child = person("me_tanf_is_dependent_child", period)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        age = person("age_in_month", period)
        # Attendance is already tested for each dependent child.
        older_pupil = person("is_citizen_or_legal_immigrant", year) & person(
            "me_tanf_pupil_lives_with_relative", year
        )
        # Rule 124A II E(1), E(3)(b). Look throughout the home, including
        # excluded caretakers. Preserve the proxy when parentage is unknown.
        home = person.household
        alone = (
            (age < age_limit.non_student)
            & (home.nb_persons() == 1)
            & person("is_pregnant", year)
        )
        first, second = co_resident_parent_indices(person, year)
        absent = has_parent_ids(person, year) & (first < 0) & (second < 0)
        no_caretaker = (
            (home.nb_persons() == 2)
            & ~home.any(age >= age_limit.non_student)
            & home.any(absent & (age < home.max(age)))
            & ~home.any(reported_caretaker(person, year))
            # An own-child or is_parent entry makes the older minor the parent.
            & ~home.any(
                person("is_parent", year)
                | (person("own_children_in_household", year) > 0)
            )
        )
        return spm_unit.any(
            child
            & ~alone
            & ~no_caretaker
            & ((age < age_limit.federal_student) | older_pupil)
        )
