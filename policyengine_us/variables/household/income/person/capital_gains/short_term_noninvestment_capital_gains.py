from policyengine_us.model_api import *


class short_term_noninvestment_capital_gains(Variable):
    value_type = float
    entity = Person
    label = "Short-term capital gains from noninvestment property"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net gain or loss from dispositions of property that was not held for "
        "investment, such as a gain on personal-use property. This amount is "
        "included in short_term_capital_gains and excluded from Form 4952. "
        "Enter the classification for each tax year it applies to."
    )
    reference = "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=3"
    calculate_output = calculate_output_add
