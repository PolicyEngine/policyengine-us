from policyengine_us.model_api import *


class ia_elects_to_carry_net_operating_loss(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Elects to carry back or carry forward an Iowa-relevant net operating loss"
    documentation = (
        "Set this on the separate return of the spouse who has a net operating "
        "loss and elects to carry it back or forward under federal or Iowa law. "
        "Defaults to false. From 2023, an election by either spouse bars the "
        "low-income exemption, tax reduction, and alternate tax for both "
        "separate returns."
    )
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/code/2024/422.5.pdf#page=1",
        "https://revenue.iowa.gov/media/4098/download?inline#page=1",
    )
