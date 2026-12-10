from policyengine_us.model_api import *


class pa_ui_full_time_weekly_wage(Variable):
    """Direct input of the claimant's full-time weekly wage under Pennsylvania Unemployment Compensation Law § 404(a)(1) (43 P.S. § 804(a)(1)) and 34 Pa. Code § 65.115.

    Section 404(a)(1) sets the weekly benefit rate at the greater of the
    benefit table's rate and 50% of the full-time weekly wage. Under
    34 Pa. Code § 65.115 that wage is what the claimant would receive for a
    full-time week of at least five full work days, from the base-year
    employer that paid the most wages, computed to the nearest dollar; the
    formulas round this input the same way. L&I uses it when a claimant
    appeals the financial determination and asks for it. For example, enter a
    $700 weekly salary here, giving a $350 rate; wages paid during the base
    year go in pa_ui_high_quarter_wages and pa_ui_base_period_wages. Leave it
    at zero to use the benefit table alone.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI full-time weekly wage"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=132",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/034/chapter65/s65.115.html",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/benefit-guide.html",
    )
