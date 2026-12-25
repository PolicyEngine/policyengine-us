from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class co_tanf_is_older_dependent_student(Variable):
    value_type = bool
    entity = Person
    label = "Colorado TANF dependent student at or above the usual child age limit"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=4805#page=4",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=7731#page=4",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6",
    )

    # September 2012 edition: 2013 is the first fully documented calendar year.
    def formula_2013(person, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf
        age = person("age", period)
        adult = person("is_adult", period)
        secondary = person("is_in_secondary_school", period)
        attendance = person("co_tanf_secondary_attendance", period)
        status = attendance.possible_values
        # The general flag can come entirely from full-time college attendance.
        inferred = person("is_full_time_student", period) & (
            ~person("is_full_time_college_student", period)
            | person("is_in_k12_school", period)
        )
        full_time = (attendance == status.FULL_TIME) | (
            (attendance == status.UNKNOWN) & inferred
        )
        older_student = (
            adult & (age < p.dependent_student_age_limit) & secondary & full_time
        )

        first_parent, second_parent = co_resident_parent_indices(person, period)
        resident_parent = (first_parent >= 0) | (second_parent >= 0)

        # With no parent links, use another adult in the assistance unit as
        # a caretaker proxy for students who are not themselves parents.
        other_adult = person.spm_unit.any(adult & ~older_student)
        infer_caretaker = ~has_parent_ids(person, period) & ~person("is_parent", period)
        residence = person("co_tanf_caretaker_residence", period)
        status = residence.possible_values
        inferred = resident_parent | (infer_caretaker & other_adult)
        has_caretaker = (residence == status.YES) | (
            (residence == status.UNKNOWN) & inferred
        )
        finishes_before_19 = person(
            "co_tanf_expected_to_finish_school_before_19", period
        )
        return older_student & has_caretaker & finishes_before_19
