from policyengine_us.model_api import *


class ia_elects_to_carry_net_operating_loss(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Elects to carry back or carry forward a net operating loss in Iowa"
    definition_period = YEAR
    documentation = (
        "Set this on the separate return of a spouse who has a net operating "
        "loss and elects to carry it back or forward. If that spouse files no "
        "separate return, set it on the filer's return. From 2023, an election "
        "by either spouse bars both separate returns from Iowa's low-income "
        "exemption, tax reduction and alternate tax. The election is the "
        "taxpayer's choice, so it defaults to false: Iowa asks for a statement "
        "with the return when a spouse will not carry the loss forward, and "
        "the model does not infer an election from a loss."
    )
    defined_for = "ia_income_tax_base_applies"
    reference = (
        # PDF pages 1-2: Iowa Code 422.5(2)(a)-(b) and (3)(a)-(b).
        "https://www.legis.iowa.gov/docs/code/2025/422.5.pdf#page=1",
        "https://revenue.iowa.gov/media/4098/download?inline#page=1",
    )
