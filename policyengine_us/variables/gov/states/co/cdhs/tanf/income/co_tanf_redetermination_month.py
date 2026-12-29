from policyengine_us.model_api import *


class co_tanf_redetermination_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Colorado Works child support redetermination month"
    documentation = (
        "Calendar month (1–12) of a renewal in the annual budget. "
        "The default of 0 uses the first month of the budget for enrolled units. "
        "For units enrolled at the start, either renewal identifies both "
        "decisions six months apart. Otherwise only the named month counts "
        "and only if enrolled then. After denial, aid resumes at the next "
        "passing renewal. Section 3.604.4.C allows earlier reapplication, "
        "but the model does not know whether the family reapplied."
    )
    definition_period = YEAR
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"
