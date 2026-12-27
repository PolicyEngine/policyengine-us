from policyengine_us.model_api import *


class mo_tanf_parent_2_is_biological_or_adoptive(Variable):
    value_type = bool
    entity = Person
    default_value = True
    label = "Missouri TANF parent_2_id names a biological or adoptive parent"
    documentation = (
        "Whether parent_2_id names this child's established biological or "
        "adoptive parent. The shared parent IDs also name stepparents. Set "
        "false when this one names a stepparent, or an alleged father "
        "whose paternity is not established."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/"
    )
    defined_for = StateCode.MO
