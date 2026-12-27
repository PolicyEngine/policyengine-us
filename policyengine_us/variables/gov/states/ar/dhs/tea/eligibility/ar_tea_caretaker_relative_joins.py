from policyengine_us.model_api import *


class ar_tea_caretaker_relative_joins(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Caretaker relative chooses to join the Arkansas TEA unit"
    documentation = (
        "Whether a relative who cares for a child whose parents live elsewhere "
        "chooses to be in the assistance unit. A relative who stays out adds "
        "nothing to the grant, and their income and resources don't count. It "
        "only matters when both parent ids of the child name people who live "
        "elsewhere."
    )
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.AR
    # 20 CAR § 502-402, PDF pages 58-61.
    reference = "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58"
