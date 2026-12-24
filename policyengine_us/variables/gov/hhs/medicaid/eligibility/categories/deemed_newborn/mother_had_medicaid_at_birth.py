from policyengine_us.model_api import *


class mother_had_medicaid_at_birth(Variable):
    value_type = bool
    entity = Person
    label = "Mother had Medicaid when this person was born"
    documentation = (
        "Whether this person's mother was covered by Medicaid on the date of "
        "this person's birth. Ohio's rule also counts coverage granted "
        "retroactively for that date and emergency Medicaid for noncitizens. "
        "It is an input. Leave it false when unknown, and "
        "the person is tested for Medicaid on current income and circumstances."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-117.pdf",
        # Ohio Admin. Code 5160:1-4-02(C)(1)(a)-(b), retroactive and emergency coverage.
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-4-02",
    )
