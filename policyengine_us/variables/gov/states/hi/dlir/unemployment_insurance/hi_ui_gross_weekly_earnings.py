from policyengine_us.model_api import *


class hi_ui_gross_weekly_earnings(Variable):
    documentation = """
    Wages payable for a week claimed, used in the HRS § 383-23 partial
    benefit reduction and the HRS § 383-1 test that a week of less than
    full-time work is a week of unemployment only if those wages are less
    than the weekly benefit amount. Stored at the annual definition period
    but holds a WEEKLY figure, assumed the same in every week claimed;
    populate it through the household calculator, test fixtures or a reform.
    Defaults to zero, so it is inert in microsimulation until supplied.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.
    """

    value_type = float
    entity = Person
    label = "Hawaii UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        # HRS § 383-23: weekly benefit less wages over the disregard
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0023.htm",
        # HRS § 383-1: unemployment
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
    )
