from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class il_tanf_excluded_foster_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "Foster child, or a foster child's own child, outside the Illinois TANF unit"
    )
    documentation = (
        "89 Ill. Adm. Code 112.300(h) bars a child on Foster Care Assistance, "
        "except in Independent Living, and that child's own children. No input "
        "records the assistance or the living arrangement, so is_in_foster_care "
        "stands in for the assistance and not being a tax dependent stands in "
        "for Independent Living. 112.148(b) counts DCFS Independent Living "
        "payments as the youth's unearned income, and no input holds them. The "
        "formula reads is_tax_unit_dependent. With no role entered, a minor in "
        "an adult's tax unit is a dependent, so for a youth under 18 in "
        "Independent Living enter is_tax_unit_dependent as false, or "
        "is_tax_unit_head as true. A foster child's own child is found only when "
        "parent_1_id or parent_2_id names the foster child. Without those links "
        "the model treats that child like any other dependent."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.148",  # (a), (b)
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.300",  # (h)
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        foster_child = person("is_in_foster_care", period) & person(
            "is_tax_unit_dependent", period
        )
        first, second = co_resident_parent_indices(person, period)
        child_of_foster_child = ((first >= 0) & foster_child[first]) | (
            (second >= 0) & foster_child[second]
        )
        return foster_child | child_of_foster_child
