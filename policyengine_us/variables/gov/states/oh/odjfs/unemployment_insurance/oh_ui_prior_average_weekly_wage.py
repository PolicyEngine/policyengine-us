from policyengine_us.model_api import *


class oh_ui_prior_average_weekly_wage(Variable):
    value_type = float
    entity = Person
    label = "Ohio UI average weekly wage in the prior benefit year"
    documentation = """
    The claimant's own average weekly wage, in whole dollars, as Ohio last
    determined it for the claimant's most recent earlier Ohio benefit year. It
    is the total pay in that claim's base-period qualifying weeks divided by
    the number of those weeks, rounded down (ORC 4141.01(O)(2)). A later
    benefit year needs covered pay of at least three times this wage since that
    year began (ORC 4141.01(R)(1)).

    Copy it from the determination for that year; if the state corrected it,
    use the corrected one. Do not enter the statewide average weekly wage, the
    new claim's average weekly wage (oh_ui_average_weekly_wage) or the weekly
    benefit amount. The weekly benefit amount is about half this wage, and less
    than half if a maximum applied. It is not enough to work this wage out,
    since two wages can give the same amount, so get the determination. If you
    have only the wages and weeks behind the determination, divide and round
    down.

    Leave it at zero for a first claim. A claimant with an earlier year and
    zero here gets no benefits. A later year without its own value keeps the
    last one entered, in the same dollars. oh_ui says which earlier year to
    describe and what else to enter. PolicyEngine cannot derive this from
    annual data, so it is a direct input.
    """
    unit = USD
    definition_period = YEAR
    # Ohio set this wage for a past benefit year. default_uprating.py keeps it
    # from growing with incomes in later years.
    quantity_type = STOCK
    default_value = 0
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.28",
    )
