from policyengine_us.model_api import *


class wa_capital_gains_deduction_share(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Reported share of shared Washington capital gains deductions"
    unit = "/1"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "For two separate returns linked by a marital unit, enter the fraction "
        "of shared deductions allocated to each return. Shares must add to one. "
        "Without shares the model splits deductions equally for equal gains "
        "and retains independent estimates for unequal gains."
    )
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.120"
