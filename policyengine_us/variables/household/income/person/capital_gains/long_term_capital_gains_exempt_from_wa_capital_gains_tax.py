from policyengine_us.model_api import *


class long_term_capital_gains_exempt_from_wa_capital_gains_tax(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital gains exempt from Washington capital gains tax"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net gain or loss included in long_term_capital_gains from sales or "
        "exchanges exempt under RCW 82.87.050, such as real estate. Enter a "
        "net loss as a negative amount. On a joint return, enter each "
        "spouse's amount even when they cancel. A blank counts as zero "
        "for that year regardless of earlier entries."
    )
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.050"
    calculate_output = calculate_output_add
