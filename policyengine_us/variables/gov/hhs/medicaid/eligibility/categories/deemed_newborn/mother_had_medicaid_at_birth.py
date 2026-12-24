from policyengine_us.model_api import *


class mother_had_medicaid_at_birth(Variable):
    value_type = bool
    entity = Person
    label = "Mother had Medicaid when this person was born"
    documentation = (
        "Whether this person's mother was covered by Medicaid on the date of "
        "this person's birth. It is an input. Leave it false when unknown, and "
        "the person is tested for Medicaid on current income and circumstances."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-117.pdf"
