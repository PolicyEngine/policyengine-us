from policyengine_us.model_api import *


class co_tanf_redetermination_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Colorado Works child support redetermination month"
    documentation = (
        "Calendar month (1–12) of a renewal in the annual budget. "
        "From April 2017, blank or zero means the first budget month and "
        "six months later for enrolled units (§§ 3.605.5.C and 3.606.1.E). "
        "For units enrolled at the start, either renewal identifies both "
        "decisions six months apart. Otherwise only the named month counts "
        "and only if enrolled then. Report zero current support each month "
        "after payments stop. Six missing reports preserve a denial, which "
        "can cost $3,720 for a parent with two children in 2026. "
        "After denial, aid resumes at the next "
        "passing renewal. Section 3.604.4.C allows earlier reapplication, "
        "but the model does not know whether the family reapplied."
    )
    definition_period = YEAR
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"
