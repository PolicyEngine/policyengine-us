from policyengine_us.model_api import *


class military_retirement_income(Variable):
    value_type = float
    entity = Person
    label = "Military retirement income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Total military retirement income, combining military retirement pay "
        "and military retirement survivor benefit payments. Enter "
        "military_retirement_pay and military_retirement_pay_survivors instead "
        "of this total. A total entered alone still counts as income, but many "
        "state income tax rules read the two amounts separately and then "
        "subtract nothing, because a total does not show whether it is a "
        "member's own pay, a survivor annuity, or pay from the NOAA or Public "
        "Health Service commissioned corps. In a run with several households, "
        "a total entered for one person also makes everyone else's total read "
        "zero (PolicyEngine/policyengine-core#810)."
    )
    reference = (
        "https://militarypay.defense.gov/Pay/Retirement/",
        "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=16",
    )
    adds = ["military_retirement_pay", "military_retirement_pay_survivors"]
