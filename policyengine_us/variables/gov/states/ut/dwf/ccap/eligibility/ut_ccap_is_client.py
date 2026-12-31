from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class ut_ccap_is_client(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Utah CCAP client"
    defined_for = StateCode.UT
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-702",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-710",
    )

    def formula(person, period, parameters):
        # R986-700-702(2) makes the CC client a parent, specified relative,
        # or court-appointed guardian. is_parent (own children in the
        # household) rather than a tax-unit role flag identifies parent
        # clients across tax-unit boundaries and keeps a minor parent
        # visible; if both parents live in the household, both are clients
        # (R986-700-710(4)(a)). When no parent lives in the household, the
        # tax-unit head or spouse proxies the nonparent caretaker client
        # (R986-700-710(4)(b)). Co-resident relatives who are not the
        # client stay excluded. Foster parents receiving DHHS foster care
        # reimbursement are themselves eligible clients
        # (R986-700-702(2)(a); R986-700-710(3)(g) and (4)(c)), so
        # is_parent correctly includes them and no foster-parent carve-out
        # applies.
        is_parent = person("is_parent", period)
        # A grandparent isn't the parent of the child in care. If parent ids
        # name a parent living here for every child, leave out a person whose
        # own children living here are all grown.
        p = parameters(period).gov.states.ut.dwf.ccap.eligibility
        child = person("age", period) < p.disabled_child_age_limit
        first, second = co_resident_parent_indices(person, period)
        unnamed = child & (first < 0) & (second < 0)
        grown = linked_child_count(person, period, ~child)
        names_me = linked_child_count(person, period, child) > 0
        # A parent by marriage also counts (45 CFR 98.2). Keep the spouse
        # of a named parent when they file together.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        spouse = is_head_or_spouse & person.tax_unit.any(names_me & is_head_or_spouse)
        only_grown = (
            (grown > 0)
            & (grown >= person("own_children_in_household", period))
            & ~names_me
            & ~spouse
        )
        is_parent = is_parent & ~(only_grown & ~person.spm_unit.any(unnamed))
        # person.spm_unit.sum already broadcasts the unit total back to
        # each member, so no explicit projection is needed.
        no_parent_present = person.spm_unit.sum(is_parent) == 0
        return is_parent | (no_parent_present & is_head_or_spouse)
