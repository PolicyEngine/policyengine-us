from policyengine_us.model_api import *


class mo_tanf_parent_2_is_verified(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF verified parent in parent ID slot 2"
    documentation = (
        "Whether parent_2_id identifies this child's established biological "
        "or adoptive parent under Missouri Temporary Assistance rules. Leave "
        "false for stepparents, unverified alleged parents and unknown links."
    )
    definition_period = YEAR
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/"
    )
    defined_for = StateCode.MO
