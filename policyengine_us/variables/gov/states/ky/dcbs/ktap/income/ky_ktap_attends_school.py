from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    has_entry,
    in_k12_school,
)
from policyengine_us.variables.gov.states.ky.dcbs.ktap.eligibility.ky_ktap_has_left_school import (
    left_school,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)

# From this age on, a child who isn't in secondary school is taken to have left
# school. A younger one can still be in a lower school. Not parameterized because
# this is an imputation rather than a policy rule.
SECONDARY_SCHOOL_AGE = 16


class ky_ktap_attends_school(Variable):
    value_type = bool
    entity = Person
    label = "Attends school for the Kentucky K-TAP earnings exclusion"
    documentation = (
        "A child aged 5 to 17 counts as attending school unless is_in_k12_school "
        "is entered as false or ky_ktap_has_left_school as true. At 16 and 17, "
        "is_in_secondary_school entered as false says the same, unless everybody "
        "in the home has false there, as on the website. A minor who is entered "
        "as the head or spouse of a return or as no child, has a child or is "
        "the oldest in the home needs an entry."
    )
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=126",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        year = period.this_year
        secondary_student = person("ky_ktap_is_full_time_secondary_student", period)
        college_student = person("is_full_time_college_student", year)
        part_time = person("is_part_time_college_student", year)
        # Section 5(2)(w) names no kind of school. Without an entry the model
        # takes everybody of 5 to 17 as a pupil. A head or spouse, somebody who
        # has a child or the oldest in the home can be the caretaker of the
        # case, so there only an entry counts. Head and spouse are also read one
        # by one, because another family's answer can blank the joint flag. It can
        # also blank the spouse flag of a minor entered as no child.
        age = person("age", year)
        caretaker = (
            person("is_tax_unit_head_or_spouse", year)
            | person("is_tax_unit_head", year)
            | person("is_tax_unit_spouse", year)
            | (has_entry(person, "is_child", period) & ~person("is_child", year))
            | person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
            | (age == person.spm_unit.max(age))
        )
        # The website enters false for everybody, so a false on secondary school
        # is an answer only if somebody in the home has true or no entry.
        secondary = person("is_in_secondary_school", year)
        answered = has_entry(person, "is_in_secondary_school", period)
        filled_in = person.spm_unit.any(secondary | ~answered)
        denied = (age >= SECONDARY_SCHOOL_AGE) & answered & ~secondary & filled_in
        entered = has_entry(person, "is_in_k12_school", period)
        pupil = in_k12_school(person, period) & (entered | ~(caretaker | denied))
        pupil = pupil & ~left_school(person, period)
        return pupil | secondary_student | college_student | part_time
