from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import count_at_home
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class hi_tanf_nonparticipating_adult_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Nonparticipating grown child or sibling for Hawaii TANF"
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18"
    )
    documentation = (
        "Under HAR 17-647-12 and 17-656.1-15, enter true only for a grown "
        "child or sibling outside the grant who provides no care and is "
        "neither a specified relative nor an essential person. A separate "
        "tax return or missing parent link cannot establish this."
    )


class hi_tanf_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Person whose needs and income count for Hawaii TANF"
    definition_period = MONTH
    # HAR 17-656.1-15(e): a unit that qualifies only through a pregnancy is the
    # pregnant person alone.
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18",
        # HAR 17-656.1-17(a) excludes SSI recipients and their income.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        pregnancy_only = person.spm_unit("hi_tanf_pregnancy_only", period)
        included = ~pregnancy_only | person("hi_tanf_pregnant_applicant", period)
        member = included & ~receives_ssi(person, period)
        reported = person("hi_tanf_nonparticipating_adult_child", period)
        if period.start < (2009, 7, 1) or not np.any(reported):
            return member
        year = period.this_year
        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        # An age-only pairing cannot override an explicit family role.
        married = ~person.marital_unit("is_couple_inferred_from_ages", year)
        spouse = count_at_home(person, married, person.marital_unit) > 1
        excluded = (
            reported
            & (person("age_in_month", period) >= 18)
            & ~person("hi_tanf_child_eligible", period)
            & ~parent
            & ~spouse
        )
        return member & ~(excluded & ~pregnancy_only)
