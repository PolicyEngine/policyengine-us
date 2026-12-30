from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class nd_tanf_is_minor_caretakers_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a minor caretaker with a North Dakota TANF case of their own"
    documentation = (
        "Identifies both able parents living with a never-married minor who "
        "has a separate case with their child. Enter both parents' IDs for "
        "the minor and the minor's ID as a parent of the baby."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_25_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_25_20.htm",
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=23",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        year = period.this_year
        home = person.spm_unit
        unit = home.reference_entity.members_entity_id
        is_caretaker = person("nd_tanf_is_caretaker", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        is_child = qualifies & ~is_caretaker
        needy = is_child & person("nd_tanf_meets_deprivation_requirement", period)

        # Both parents are at home, and neither is incapacitated. Otherwise the
        # minor is deprived too, and one household holds everybody.
        able = is_caretaker & _is_able(person, period, parameters)
        first, second = co_resident_parent_indices(person, year)
        both_able_at_home = (
            (first >= 0)
            & (second >= 0)
            & able[first]
            & able[second]
            & (unit[first] == unit)
            & (unit[second] == unit)
        )
        minor_caretaker = (
            needy
            & both_able_at_home
            & (person("age_in_month", period) < 18)
            & (linked_child_count(person, year, needy) > 0)
            & ~person("nd_tanf_ever_married", period)
        )
        if not np.any(minor_caretaker):
            return minor_caretaker
        their_child = needy & (
            ((first >= 0) & minor_caretaker[first])
            | ((second >= 0) & minor_caretaker[second])
        )
        parent = linked_child_count(person, year, minor_caretaker) > 0
        # Keep the joint budget for another eligible child, another caretaker,
        # a non-deprived child still included, or separately budgeted families.
        stays_in = is_child & ~needy & ~person("nd_tanf_is_left_out_child", period)
        other = (needy & ~minor_caretaker & ~their_child) | stays_in
        heads = person("nd_tanf_is_separate_family_head", year)
        settled = ~home.any(other | (is_caretaker & ~parent)) & (home.sum(heads) <= 1)
        return parent & settled
