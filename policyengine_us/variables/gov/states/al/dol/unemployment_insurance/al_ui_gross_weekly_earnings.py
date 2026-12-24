from policyengine_us.model_api import *


class al_ui_gross_weekly_earnings(Variable):
    """Direct input: wages payable to the claimant with respect to one claimed
    week, used in the Ala. Code § 25-4-73(a) partial payment. Stored at the
    annual definition period but holds a single weekly figure: one
    representative week of total or partial unemployment, applied to every
    claimed week, the waiting week included. Claims whose weeks carry
    different earnings are not modeled.

    Enter the week's gross wages as § 25-4-16(b) defines wages ("every form
    of remuneration paid or received for personal services"); dismissal or
    severance payments are not wages (§ 25-4-16(b)(8)). Wages at or above
    the weekly benefit amount mean the individual is not unemployed that
    week (§ 25-4-71), so the week pays nothing.

    PolicyEngine cannot derive weekly earnings during a claim from annual
    data. The default of zero pays the full weekly benefit amount.
    """

    value_type = float
    entity = Person
    label = "Alabama UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-16",
        "https://alaleg.gov/code-of-alabama?section=25-4-73",
    )
