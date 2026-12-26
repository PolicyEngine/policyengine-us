from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


class nd_tanf_is_stepparent(Variable):
    value_type = bool
    entity = Person
    label = "Stepparent whom North Dakota TANF doesn't pay for"
    documentation = (
        "The spouse of a parent, without an eligible child of their own at home. "
        "Only parent ids show this. If a child has none, or the ids name both "
        "spouses, nobody counts as a stepparent. If a child's ids name only one of "
        "two parents at home, the other one counts as a stepparent, so enter both. "
        "If one of the two is incapacitated, disabled, on SSI or 65 or older, a "
        "child with only one id doesn't make the other one a stepparent. Then enter "
        "the second id too: an id that names nobody at home shows a parent who lives "
        "elsewhere. "
        "The grant leaves out a stepparent's needs and counts part of their income "
        "(nd_tanf_stepparent_income)."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # "No stepparent may be included as a second eligible caretaker"
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        # N.D.A.C. 75-02-01.2-01(12), PDF pages 4-5
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=4",
    )

    def formula(person, period, parameters):
        year = period.this_year
        is_caretaker = person("nd_tanf_is_caretaker", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        parent = person("nd_tanf_is_known_parent", period)

        # Spouses share a return or a marital unit.
        unit = person.spm_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year)
        files_with_parent = filer & (
            person.tax_unit.max(where(filer & parent, unit, -1)) == unit
        )
        married_to_parent = person.marital_unit.max(where(parent, unit, -1)) == unit
        # Without roles, the model can take a parent and a grown child for a couple.
        first, second = co_resident_parent_indices(person, year)
        own_relative = (
            ((first >= 0) & parent[first])
            | ((second >= 0) & parent[second])
            | (linked_child_count(person, year, parent) > 0)
        )
        is_child = qualifies & ~is_caretaker
        without_ids = is_child & ~has_parent_ids(person, year)

        # A single id can leave out a second parent at home. If one of the two is
        # incapacitated, that parent is an eligible caretaker. So the ids then have to
        # show that this person isn't the parent: every child has two ids, or a child
        # names this person. Somebody on SSI stays out either way.
        incapacitated = is_caretaker & ~_is_able(person, period, parameters)
        either_incapacitated = person.tax_unit.any(
            incapacitated
        ) | person.marital_unit.any(incapacitated)
        both_ids = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        ids_are_complete = ~person.spm_unit.any(is_child & ~both_ids) | (
            linked_child_count(person, year) > 0
        )
        ssi = person("nd_tanf_receives_ssi", period)
        known = ids_are_complete | ~either_incapacitated | ssi
        return (
            is_caretaker
            & ~parent
            & (files_with_parent | married_to_parent)
            & ~own_relative
            & ~person.spm_unit.any(without_ids)
            & known
            & person.spm_unit("nd_tanf_budgets_stepfamily", period)
        )
