from policyengine_us.model_api import *


class de_tanf_meets_student_rule(Variable):
    value_type = bool
    entity = Person
    label = "Attends school full time and will graduate before age 19 for Delaware TANF"
    documentation = (
        "An 18-year-old in secondary school makes a family eligible only if both "
        "are true. True when unknown. Enter false if the student attends part "
        "time or will graduate on or after the nineteenth birthday. Then a "
        "student who is the child of the family isn't in the assistance unit "
        "(see de_tanf_is_assistance_unit_member), so the family size is smaller. "
        "The child's wages don't count either way. Entering is_full_time_student "
        "as false isn't enough, because an entry for one person makes that "
        "variable false for everybody without one."
    )
    definition_period = MONTH
    default_value = True
    # DSSM 3027.1, PDF pages 37-38
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38"
    defined_for = StateCode.DE
