from policyengine_us.model_api import *


class ks_ui_base_period_wages_after_removal(Variable):
    documentation = """
    Total base-period wages left after K.S.A. 44-705(e) takes some away. Enter
    the amount left, not the amount taken out. The "Wages left" part of ks_ui
    says which wages to take out.

    Used only for a claimant who falls short of ks_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing. If the law takes nothing away,
    enter the amount in ks_ui_base_period_wages here too.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, which can change
    the result.

    Direct input; annual data cannot derive Kansas base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "Kansas UI base-period wages left after the law removes some"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )
