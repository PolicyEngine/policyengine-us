from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    tax_unit_parent_paths,
    verified_parent_indices,
)


class mo_tanf_non_parent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF non-parent caretaker considered for the assistance unit"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-300",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-35/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-40/",
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-1994-title42-section606&num=0&edition=1994",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # A caretaker is a tax-unit head or spouse, not claimed as a
        # dependent, whose tax unit has a dependent child; see
        # mo_tanf_is_assistance_unit_member.
        dependent_child = person("mo_tanf_dependent_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        caretaker = (
            head_or_spouse & ~is_dependent & person.tax_unit.any(dependent_child)
        )
        non_parent = person("mo_tanf_is_non_parent_caretaker", period.this_year)
        # Under DSS Manual 0210.005.05 and 0210.005.10, a parent in the
        # home excludes a non-parent caretaker unless the parent is a
        # cash-eligible child. SSI recipients still count as parents in
        # the home even though their needs are excluded from the grant.
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        cash_eligible_child = dependent_child & ~is_ssi_recipient
        unknown_child, tax_unit_parent = tax_unit_parent_paths(
            person, period, dependent_child
        )
        parent_caretaker = caretaker & (tax_unit_parent | unknown_child)
        parent_in_home = person.tax_unit.any(
            (parent_caretaker | (tax_unit_parent & ~cash_eligible_child)) & ~non_parent
        )
        # Check each dependent child's own links so a parent of a child
        # in another tax unit does not exclude an unrelated caretaker.
        parent_can_be_payee = ~cash_eligible_child & ~non_parent
        linked_parent_in_home = np.zeros(person.count, dtype=bool)
        for parent in verified_parent_indices(person, period.this_year):
            linked_parent_in_home |= (parent >= 0) & parent_can_be_payee[parent]
        parent_in_home |= person.tax_unit.any(dependent_child & linked_parent_in_home)
        # DSS Manual 0210.005.35: an NPCR who receives SSI, SSI-SP or SP
        # cannot have their needs and income included. SP receipt is not
        # observable (see mo_tanf_is_assistance_unit_member).
        candidate = caretaker & non_parent & ~parent_in_home & ~is_ssi_recipient
        # One caretaker relative per married couple. This is an
        # interpretation: no Missouri source addresses two spouses who are
        # both relatives of the child. DSS Manual 0210.005.35 budgets "the
        # NPCR" together with "his/her spouse" and treats the spouse as a
        # separate person whose absence or SSI makes the NPCR needy. The
        # AFDC definition Missouri's rules descend from covered "the needs
        # of the relative with whom any dependent child is living (and the
        # spouse of such relative ... if such relative is the child's
        # parent ...)" (42 U.S.C. 606(b), 1994 edition), adding the spouse
        # only for a parent. So the other spouse enters only the neediness
        # budget. Take the tax-unit head, or the spouse when the head
        # cannot be included.
        head = person("is_tax_unit_head", period.this_year)
        head_is_candidate = person.tax_unit.any(candidate & head)
        return candidate & (head | ~head_is_candidate)
