from policyengine_us.model_api import *


class loss_ald(Variable):
    value_type = float
    entity = TaxUnit
    label = "Business and capital loss ALD"
    unit = USD
    documentation = (
        "Above-the-line deduction from gross income for business and capital losses."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s165/",
        "https://uscode.house.gov/us/usc/t26/s461/#l",
        "https://uscode.house.gov/us/usc/t26/s1211/#b",
    )

    # Business losses allowed under section 461(l), plus capital losses
    # allowed under section 1211(b): to the extent of capital gains, and a net
    # loss of up to $3,000.
    adds = [
        "limited_business_loss",
        "capital_losses_allowed_against_gains",
        "limited_capital_loss",
    ]
