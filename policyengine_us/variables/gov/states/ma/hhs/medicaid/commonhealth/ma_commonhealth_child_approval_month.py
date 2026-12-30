from policyengine_us.model_api import *


class ma_commonhealth_child_approval_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MA
    label = "Month of the child's CommonHealth eligibility determination"
    documentation = (
        "Zero means billing was already active at the start of the year. "
        "130 CMR 506.011(C)(1) starts billing in the following month."
    )
    reference = "https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=9"
