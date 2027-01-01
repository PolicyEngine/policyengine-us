from policyengine_us.model_api import *


class capital_gains_on_principal_residence(Variable):
    value_type = float
    entity = Person
    label = "Taxable gain on a principal residence"
    unit = USD
    documentation = (
        "Taxable gain from the sale or exchange of your main home after the "
        "IRC section 121 exclusion of up to $250,000 or $500,000. Leave this "
        "blank if the gain is fully excluded. This amount is already included "
        "in long_term_capital_gains and does not add to income."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.long_term_capital_gains_per_capita"
    reference = dict(
        title="26 U.S. Code § 121",
        href="https://uscode.house.gov/us/usc/t26/s121/",
    )
