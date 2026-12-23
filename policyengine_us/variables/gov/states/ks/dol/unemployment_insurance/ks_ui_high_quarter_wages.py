from policyengine_us.model_api import *


class ks_ui_high_quarter_wages(Variable):
    documentation = """
    Highest total wages for insured work paid in one quarter of the base period
    of the claim being modeled. ks_ui_base_period_wages says which quarters and
    which wages to use, assigned federal service included, and when to take out
    wages earned before an earlier claim.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes, and so can the weekly
    benefit amount.

    Direct input; annual data cannot derive Kansas base-period quarters.
    """

    value_type = float
    entity = Person
    label = "Kansas UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )
