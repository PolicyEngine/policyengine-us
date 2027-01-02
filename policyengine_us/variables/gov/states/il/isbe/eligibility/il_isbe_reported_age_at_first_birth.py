from policyengine_us.model_api import *


class il_isbe_reported_age_at_first_birth(Variable):
    value_type = float
    entity = Person
    label = "Reported age in years at first birth for Illinois early childhood programs"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Age reported in the parent interview. A negative value means no "
        "response. The model then estimates it from the oldest child at home "
        "who can be the parent's own. It doesn't take a child less than 12 "
        "years younger for one, so report an earlier birth. "
        "For a parent claimed as a dependent, the model estimates "
        "the first birth from parent IDs or from own_children_in_household "
        "if that count, without linked children less than 12 years younger, "
        "covers everyone at home at least 12 years younger than the parent, "
        "apart from anyone whose parent IDs name two other parents or one of "
        "the parent's own parents. "
        "Report the age when the household can't show the first birth: the "
        "firstborn lives elsewhere, a child's parent ids name a stepparent, "
        "a dependent parent's count includes a stepchild or an adopted child, "
        "or an older child has no parent ids beside younger children who have "
        "them. Include every linked stepchild in own_children_in_household, "
        "even when the model's 12-year minimum age gap rules out using that "
        "link to estimate a birth. If the count cannot distinguish your own "
        "child from a relative, report your age at first birth or identify "
        "both parents of the other child. For an adult without an own child "
        "at home, enter is_parent as false. A reported age at first birth "
        "overrides the estimate in every case."
    )
    reference = (
        "https://www.isbe.net/Documents/PI-sample-parent-interview-form.pdf#page=4"
    )
    defined_for = StateCode.IL
