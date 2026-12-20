from policyengine_us.model_api import *


class pa_ui_high_quarter_wages(Variable):
    """Direct input of the claimant's highest quarterly wages under Pennsylvania Unemployment Compensation Law § 404(b) (43 P.S. § 804(b)).

    Enter the total wages paid in the base-year calendar quarter in which
    wages were highest. The base year is the first four of the last five
    completed calendar quarters before the benefit year (§ 4(a)). For
    example, base-year quarters that paid $7,500, $4,000, $300 and $200 give
    $7,500 here and $12,000 in pa_ui_base_period_wages. The formulas round
    this input to the nearest dollar, as § 404(b) does.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Pennsylvania UI is inert in dataset runs unless it is
    supplied.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI highest quarterly wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
    )
