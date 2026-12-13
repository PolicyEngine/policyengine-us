from policyengine_us.model_api import *


class de_tanf_unborn_child_father_in_unit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The father of the unborn child is in the Delaware TANF unit"
    documentation = (
        "For a two-person unit with a due-month pregnancy, a co-resident spouse "
        "is treated as the father by default. Supply this input if the other "
        "member is the father and the parents are unmarried, or if the spouse "
        "is not the father."
    )
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18"
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        due = person("de_tanf_due_month_pregnant", period)
        if not due.any():
            return False
        couple_size = person.marital_unit.sum(np.ones_like(due, dtype=int))
        return spm_unit.any(due & (couple_size == 2))
