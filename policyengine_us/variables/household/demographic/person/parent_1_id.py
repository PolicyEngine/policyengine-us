from policyengine_us.model_api import *


class parent_1_id(Variable):
    value_type = int
    entity = Person
    label = "First parent's person ID"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "person_id of one of this person's parents, 0 when unknown. Name "
        "natural, adoptive and step parents alike: 42 CFR 435.603(b) defines "
        "parents, children and siblings to include step relatives, and CPS "
        "PEPAR1 and PEPAR2 name a co-resident parent of any type. An id "
        "resolves among household members for rules that require living "
        "together and, for the claimed-by-parent test, among the members of "
        "the claiming tax unit: the person's own, or a known claiming tax "
        "unit elsewhere. An id that names a co-resident resolves to that "
        "co-resident. An id that resolves to no one is an absent parent, "
        "which still identifies siblings. When the ids name exactly one "
        "parent the person lives with, Medicaid MAGI rules also treat that "
        "parent's co-resident spouse, shown by a joint return or by a "
        "two-person marital unit with the cohabiting-spouses flag, as a step "
        "parent. A reported child count can fill blank slots when the "
        "remaining children and parent are unambiguous. Several slots are "
        "filled only if younger adults in the family at home cannot explain "
        "the remaining count. Parent IDs resolve doubts. An absent parent's "
        "id blocks that slot and can narrow the matches for another child. "
        "Supply ids to distinguish a parent from an aunt or grandmother. "
        "The assumed age gap for counts does not restrict named parents. "
        "Because 0 means unknown, real person ids must be nonzero, "
        "and the default person_id starts at 0, so supply person_id with "
        "parent ids. Ids are compared after int32 storage. Every member of a "
        "household and of a tax unit needs a distinct nonzero int32 "
        "person_id, and when any tax unit spans households or any "
        "medicaid_claiming_tax_unit_id is set, person ids must be distinct "
        "across the whole simulation. An id that matches two members of one "
        "household or tax unit breaks this contract and resolves to neither. "
        "For Minnesota's newborn care credit, enter a grandchild's actual "
        "parent's nonzero ID even if absent. Without parent IDs the model "
        "assumes the newborn is the filers' own child."
        " For Louisiana CCAP, show separately filing spouses with a shared "
        "marital unit or is_household_head and is_household_spouse. For a child "
        "in care claimed by a grandparent, name the parent on the child, and "
        "name the grandparent on that parent or enter "
        "is_parent_of_filer_or_spouse for the grandparent. This doesn't settle a "
        "home in which the grandparent also claims the child's grown parent. "
        "Adding a tax unit for the parent and the child settles that one. "
        "Once the parent is known, that parent's own_children_in_household can "
        "also show another child whom a grandparent claims, if only one "
        "assignment is possible."
    )
