from policyengine_us.model_api import *


class de_ui_gross_weekly_earnings(Variable):
    """Wages payable to the claimant for a week of partial unemployment, used
    to reduce the weekly benefit under 19 Del. C. § 3313(m). Under § 3302(26)
    a week with wages counts as unemployment only if it is a "week of less
    than full-time work" with wages payable below the weekly benefit amount
    plus the greater of $10 or 50% of it, and weeks_unemployed counts only
    weeks of unemployment. This input therefore describes the wages of a
    representative week of less than full-time work; a full-time week is not
    a week of unemployment and belongs in neither input. Count every
    otherwise qualifying week under § 3302(26). After a layoff from a
    full-time job, a claimant who continues unchanged work at a separate
    part-time job can draw partial benefits (Delaware DOL employer FAQs);
    enter the wages payable from that job here. A cut in a claimant's
    established part-time hours can also qualify (Annand v. Unemployment
    Insurance Appeal Board, Del. Super. Ct. 2011). 19 DE Admin. Code 1202
    § 22.1 supplies the definition for the partial claim procedure of a
    worker still attached to the employer, and ordinary fluctuations in an
    as-needed schedule do not establish eligibility by themselves (Sheene v.
    Unemployment Insurance Appeal Board, Del. Super. Ct. 2023). Wages count
    when payable, whether or not paid. Stored at the annual definition
    period but holds a single WEEKLY figure, assumed the same for every week
    claimed.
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
        # Partial benefits after a full-time layoff with a continuing part-time job
        "https://labor.delaware.gov/divisions/unemployment-insurance/employer-faqs/",
        # Annand v. Unemployment Insurance Appeal Board (2011), reduced part-time hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Sheene v. Unemployment Insurance Appeal Board (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
    )
