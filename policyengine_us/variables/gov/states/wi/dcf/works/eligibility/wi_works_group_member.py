from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works.eligibility._wi_works_family import (
    children_of,
    custodial_parents,
    parents_of,
    resident_parents,
)


class wi_works_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Wisconsin Works group modeled in this SPM unit"
    documentation = (
        "Identify parents with parent_1_id and parent_2_id. Use a consistent "
        "ID outside the household for each absent parent. Report custody with "
        "wi_works_parent_1_has_custody and wi_works_parent_2_has_custody."
    )
    definition_period = YEAR
    reference = "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(s)"
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        dependent = person("wi_works_dependent_child", period)
        parents = resident_parents(person, period, dependent)
        # Wis. Stat. 49.141(1)(i) and (s): children come in through a parent with
        # custody. A resident nonmarital coparent needs no custody.
        with_custody = custodial_parents(person, period, parents)
        adult = person("is_adult", period)
        custodial = parents_of(dependent, with_custody)
        parent = parents_of(np.ones(person.count, dtype=bool), parents)
        # Pick a custodial parent, another parent, or the oldest member, in
        # that order. The last two cases let a single person use the financial
        # test even when no dependent child qualifies.
        priority = where(adult & custodial, 2, adult & parent)
        unit = person.spm_unit
        first = (
            person.get_rank(
                unit, -person("age", period), priority == unit.max(priority)
            )
            == 0
        )

        spouse = person.marital_unit.any(first) & (
            person.marital_unit.min(unit.reference_entity.members_entity_id)
            == person.marital_unit.max(unit.reference_entity.members_entity_id)
        )
        # Inferred marital units can pair adults without a reported spouse.
        spouse = spouse & ~children_of(first, parents) & ~parents_of(first, parents)
        coparent = parents_of(dependent & children_of(first, with_custody), parents)
        applicants = first | spouse | coparent
        children = dependent & children_of(applicants, with_custody)
        grandchildren = dependent & children_of(children, with_custody)
        return applicants | children | grandchildren
