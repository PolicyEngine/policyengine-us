from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    dependent_children,
)
from policyengine_us.variables.gov.states.wi.dcf.works.eligibility._wi_works_family import (
    children_of,
    parents_of,
    resident_parents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    possible_parent,
)


class wi_works_group_is_known(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Works group can be used for the financial tests"
    definition_period = YEAR
    reference = "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(s)"
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        member = spm_unit.members("wi_works_group_member", period)
        return spm_unit.any(member) & ~spm_unit.any(~member)

    def formula_2011_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("wi_works_group_member", period)
        child_age = dependent_children(person, period, parameters)
        parents = resident_parents(person, period, child_age)
        # An inferred parent can have a separate group, but only an explicit
        # link establishes a relationship across the group boundary.
        linked = has_parent_ids(person, period)
        related = (linked & children_of(member, parents)) | parents_of(
            linked & member, parents
        )
        both = (person("parent_1_id", period) != 0) & (
            person("parent_2_id", period) != 0
        )
        incomplete = member & person("wi_works_dependent_child", period) & ~both
        resolved = related | where(child_age, both, ~person.spm_unit.any(incomplete))
        separate_group = (
            parents_of(child_age, parents)
            | possible_parent(person, period)
            | person("is_pregnant", period)
        )
        uncertain = ~member & (~resolved | separate_group)
        return spm_unit.any(member) & ~spm_unit.any(uncertain)
