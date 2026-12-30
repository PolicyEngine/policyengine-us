from policyengine_us.model_api import *


class de_ui_gross_weekly_earnings(Variable):
    documentation = """
    Wages payable to the claimant for a week of partial unemployment, which
    reduce the weekly benefit (19 Del. C. § 3313(m)). Enter one weekly figure;
    the model uses it for every week claimed. The default, zero, is total
    unemployment. Wages count when they are payable, whether or not paid.

    § 3302(26) counts a week with wages as unemployment only if it is a "week
    of less than full-time work" with wages payable below the weekly benefit
    amount plus the greater of $10 or 50% of it. A full-time week is not a week
    of unemployment and belongs neither here nor in weeks_unemployed. de_ui
    says which weeks to count. They include those of a claimant who keeps a
    separate part-time job after losing a full-time one: enter the wages
    payable from that job here.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    Direct input; annual data cannot derive earnings for a claimed week.
    """

    value_type = float
    entity = Person
    label = "Delaware UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. § 3313(m), partial benefit
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(26), unemployment and partial unemployment
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        # 19 DE Admin. Code 1202 § 22.1, partially unemployed individual
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=10",
        # Partial benefits after a full-time layoff with a continuing part-time job
        "https://labor.delaware.gov/divisions/unemployment-insurance/employer-faqs/",
        # Del. Super. Ct., C.A. No. S10A-05-003 (2011), reduced hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Del. Super. Ct., C.A. No. N23A-02-001 (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
    )
