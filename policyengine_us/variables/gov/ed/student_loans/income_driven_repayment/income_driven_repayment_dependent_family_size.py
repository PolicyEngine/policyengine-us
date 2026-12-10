from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class income_driven_repayment_dependent_family_size(Variable):
    value_type = int
    entity = Person
    label = "Income-driven repayment family size of a tax dependent"
    documentation = (
        "Family size under 34 CFR 685.209(b)(9) of a borrower whom another "
        "taxpayer claims as a dependent, for the Income-Based Repayment, "
        "SAVE, Pay As You Earn and Income-Contingent Repayment plans. It "
        "counts the borrower and their own children who live with them "
        "(own_children_in_household, or co-resident people whose parent_1_id "
        "or parent_2_id names the borrower), assuming the borrower provides "
        "more than half of each child's support, as 685.209(b)(9)(i)(C) "
        "requires. A person who files a joint return is not a dependent "
        "(26 U.S.C. 152(b)(2)), so no spouse is counted (685.209(b)(9)(i)(B)). "
        "Other people the borrower supports (685.209(b)(9)(i)(D)) are not "
        "modeled. An explicit input overrides the count. It is zero for the "
        "head and spouse of a tax unit, whose payments use the tax unit's "
        "size instead."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(b)(9)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(b)(15)",
        "https://www.law.cornell.edu/uscode/text/26/152#b_2",
    )

    def formula(person, period, parameters):
        # Either source can identify a child, and neither erases the other,
        # as in is_parent.
        own_children = max_(
            person("own_children_in_household", period),
            linked_child_count(person, period),
        )
        return 1 + own_children
