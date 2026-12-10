from policyengine_us.model_api import *


class de_ui_gross_weekly_earnings(Variable):
    """Wages payable to the claimant for a week of partial unemployment, used
    to reduce the weekly benefit under 19 Del. C. § 3313(m). Under § 3302(26)
    a week with wages counts as unemployment only if it is a "week of less
    than full-time work" with wages payable below the weekly benefit amount
    plus the greater of $10 or 50% of it, and weeks_unemployed counts only
    weeks of unemployment. This input therefore describes the wages of a
    representative week of less than full-time work; a full-time week is not
    a week of unemployment and belongs in neither input. For a claimant who
    stays with the same employer, the week must fall short of the claimant's
    regular full-time hours for lack of work (19 DE Admin. Code 1202
    § 22.1); a week of an as-needed job worked on its usual terms does not
    qualify on those facts alone. Wages count when
    payable, whether or not paid. Stored at the annual definition period but
    holds a single WEEKLY figure, assumed the same for every week claimed.
    PolicyEngine has no per-week earnings concept, so this is a direct input;
    populate it via test fixtures or a reform. It defaults to zero (total
    unemployment).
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
    )
