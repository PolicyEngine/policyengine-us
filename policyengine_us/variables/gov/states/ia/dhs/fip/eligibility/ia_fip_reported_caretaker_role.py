from policyengine_us.model_api import *


class IAFIPCaretakerRole(Enum):
    NOT_REPORTED = "Not reported"
    NONE = "Neither a parent nor a specified relative in the FIP family"
    PARENT = "Natural or adoptive parent in the home"
    STEPPARENT = "Able-bodied stepparent outside the grant"
    INCLUDED_RELATIVE = (
        "Specified relative or stepparent who qualifies to join the grant"
    )
    EXCLUDED_RELATIVE = "Specified relative who cares for the child outside the grant"


class ia_fip_reported_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NOT_REPORTED
    label = "Reported role of an Iowa FIP caretaker"
    definition_period = MONTH
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31"
    )
    documentation = (
        "Use EXCLUDED_RELATIVE for a relative who cares for the child but "
        "stays outside the grant. If also a parent to other children, keep "
        "the parental role and report CHILD_ONLY in ia_fip_separate_application "
        "on each child applying separately with absent parents. "
        "Supply this for relatives other than parents, for a stepparent whom "
        "the child's parent ids name (those ids cover natural, adoptive and "
        "step parents alike), and for unrelated adults. Enter NONE from the "
        "month in which no child of the caretaker's own is left, for example "
        "because the grandchild is too old. The role shows the relationship to a "
        "child whom is_related_to_head_or_spouse calls unrelated, unless such a "
        "grandchild or a second child entered as unrelated lives there."
    )
