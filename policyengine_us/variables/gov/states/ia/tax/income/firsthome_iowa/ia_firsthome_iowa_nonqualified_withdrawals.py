from policyengine_us.model_api import *


class ia_firsthome_iowa_nonqualified_withdrawals(Variable):
    value_type = float
    entity = Person
    label = "Iowa FirstHome Iowa nonqualified withdrawals previously deducted"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Refunds on cancellation of a FirstHome Iowa participation agreement "
        "and withdrawals or transfers from the FirstHome Iowa program trust "
        "for purposes other than qualified homebuyer expenses, to the extent "
        "deducted as contributions on an earlier Iowa return. Iowa adds this "
        "amount back on Schedule 1, line 11, code h."
    )
    # PDF pages 65-66
    reference = (
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
        "https://revenue.iowa.gov/media/4687/download?inline#page=65",
    )
