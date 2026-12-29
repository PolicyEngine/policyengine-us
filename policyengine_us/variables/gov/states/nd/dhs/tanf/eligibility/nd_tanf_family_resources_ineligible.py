from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_family_resources_eligible import (
    family_heads,
)


def school_details_supplied(person, period):
    # In a situation a missing boolean and an explicit false have the
    # same stored value. Check the entries for this student only.
    fields = (
        ("is_full_time_student", period.this_year),
        ("nd_tanf_is_full_time_student", period),
        ("nd_tanf_expected_to_finish_school_before_19", period),
    )
    simulation = person.simulation
    people = (simulation.situation_input or {}).get("people", {})
    if people and len(people) == person.count:
        return np.array(
            [
                any(str(when) in entry.get(name, {}) for name, when in fields)
                for entry in people.values()
            ]
        )
    # Array inputs cover all rows.
    return person.filled_array(
        any(has_input_for_period(simulation, name, when) for name, when in fields)
    )


class nd_tanf_family_resources_ineligible(Variable):
    value_type = bool
    entity = Person
    label = "Member of a separately tested family excluded from North Dakota TANF"
    definition_period = MONTH
    defined_for = StateCode.ND
    # N.D.A.C. 75-02-01.2-01(10)(c), -22 and -63(6), PDF pages 4, 19, 42
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"

    def formula(person, period, parameters):
        spm = person.spm_unit
        head = family_heads(person, period.this_year)
        split = spm.sum(head) > 1
        if not np.any(split):
            return split
        passes = person.tax_unit("nd_tanf_family_resources_eligible", period)
        # A different return cannot supply this family's eligible member
        # or dependent child. Keep the secondary-school proxy when neither
        # attendance nor expected completion was supplied.
        year = period.this_year
        tax = person.tax_unit
        excluded = (
            person("nd_tanf_receives_ssi", period)
            | person("nd_tanf_is_left_out_child", period)
            | person("nd_tanf_is_stepparent", period)
            | person("nd_tanf_is_outside_household", period)
        )
        status = person("is_citizen_or_legal_immigrant", year)
        child = person("is_person_demographic_tanf_eligible", period) & ~person(
            "nd_tanf_is_caretaker", period
        )
        student = child & (person("age", year) == 18)
        if np.any(split & student):
            full_time = person("nd_tanf_is_full_time_student", period)
            finishes = person("nd_tanf_expected_to_finish_school_before_19", period)
            supplied = school_details_supplied(person, period)
            child = child & (~student | ~supplied | (full_time & finishes))
        passes = passes & tax.any(status & ~excluded) & tax.any(child)
        return split & tax.any(head) & ~passes
