from policyengine_us.model_api import *


class co_tanf_redetermination_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Colorado Works child support redetermination month"
    documentation = (
        "Calendar month (1–12) of a renewal in the annual budget. "
        "The default of 0 uses the first month of the budget for enrolled units. "
        "Aid is renewed every six months, so the renewal six months earlier "
        "counts too if it falls in the budget. The month has no effect unless "
        "is_tanf_enrolled is true for the first month or for this one."
    )
    definition_period = YEAR
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"
