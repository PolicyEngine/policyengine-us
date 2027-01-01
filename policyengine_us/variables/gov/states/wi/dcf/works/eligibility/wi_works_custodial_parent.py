from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    dependent_children,
    has_linked_child,
    reported_values,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    household_has_parent_ids,
    possible_parent,
)


class wi_works_custodial_parent(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Works custodial parent"
    definition_period = MONTH
    documentation = (
        "When a dependent child lives in the unit, a positive own-child "
        "count or reported parenthood is taken as custody. The count can "
        "include grown children, so without parent IDs reported parenthood "
        "comes first. Parent IDs settle whose child it is. "
        "Without another custodial parent, a head or spouse "
        "claiming a child in the home can apply. Set this flag false for a "
        "noncustodial claimant. With IDs, report custody on each child using "
        "wi_works_parent_1_has_custody and wi_works_parent_2_has_custody. "
        "If only some children have IDs, a parent whose own child count "
        "exceeds the number naming them also qualifies when a dependent "
        "child in their SPM unit has neither parent ID."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/145",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141",
    )
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        year = period.this_year
        children = dependent_children(person, period, parameters)
        custodial = has_linked_child(person, year, children)
        unlinked_child = children & ~has_parent_ids(person, year)
        reported = reported_values(person, "is_parent", year)
        parent = possible_parent(person, year) & ~np.equal(reported, False)
        declared = np.equal(reported, True) & ~household_has_parent_ids(person, year)
        parent &= declared | ~person.spm_unit.any(declared)
        return custodial | (parent & person.spm_unit.any(unlinked_child))
