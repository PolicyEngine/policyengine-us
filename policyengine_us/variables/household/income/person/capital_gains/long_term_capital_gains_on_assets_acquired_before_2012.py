from policyengine_us.model_api import *


class long_term_capital_gains_on_assets_acquired_before_2012(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital gains on assets acquired before 2012 or on unknown dates"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net gain or loss included in long_term_capital_gains from assets "
        "acquired before January 1, 2012, or on an unknown date. Enter a "
        "net loss as a negative amount. For a gift or an "
        "inheritance, use the date the giver or deceased person bought the "
        "asset. On a joint return, enter each spouse's amount even when "
        "they cancel. A blank counts as zero for that year regardless of "
        "earlier entries."
    )
    reference = (
        "https://www.azleg.gov/ars/43/01022.htm",
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140i.pdf#page=32",
    )
    calculate_output = calculate_output_add
