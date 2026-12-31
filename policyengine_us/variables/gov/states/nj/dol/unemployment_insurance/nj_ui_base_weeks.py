from policyengine_us.model_api import *


class nj_ui_base_weeks(Variable):
    documentation = """
    Base weeks in the base year that applies to the claim, regular or
    alternative (see nj_ui_base_period_wages), under N.J.S.A. 43:21-19(t)(3):
    calendar weeks in which the claimant earned from an employer at least 20
    times the minimum wage in effect on October 1 of the year before the
    benefit year begins, rounded up to a dollar ($283 in 2024, $303 in 2025,
    $310 in 2026 and $319 in 2027). The base_week_amount parameter lists
    earlier amounts back to 2014. A 2014 claim continuing in 2015 keeps
    the $145 base-week test, $7,300 alternative and $636 weekly maximum.
    Earlier claims use fallback earnings tests. The weekly maximum goes
    back to $624 in 2013 and uses a fallback before then.
    For example, for a benefit year beginning
    in 2026, 30 weeks at $400 and 10 weeks at $250 from one
    employer give 30 base weeks and $14,500 of base-period wages.
    - A week with more than one employer counts once for each employer paying
      at least that amount. The weeks of work for a later benefit year
      (unemployment_insurance_insured_weeks_since_prior_benefit_year) are a
      different count, with other dates and no minimum pay.
    - Count weeks in the same base year as nj_ui_base_period_wages, and only
      the work whose pay it says to include. That includes federal service
      assigned to New Jersey on a claim based on it, and base-year work
      transferred from other states on a combined-wage claim that New Jersey
      pays (20 C.F.R. § 616.8(a)). First take out the wages that an earlier
      valid claim required, which cannot be used again (N.J.A.C. 12:17-5.4(a)).
      Then count, for each employer, the weeks in which the wages that are left
      reach the amount. The rule speaks of wages, not weeks, so counting this
      way is the model's reading. nj_ui_base_period_wages says which wages are
      used up and what is not settled; the model counts whatever is entered.
    - A week that falls in two calendar quarters goes in the quarter with four
      or more of its days, as NJDOL tells employers to report it.
    - For a claim that continues past January 1, keep the claim's own count,
      made with the amount for the year the claim began. A later year without
      its own value keeps the last one entered.

    This direct input cannot be derived from annual data and defaults to 0.
    """

    value_type = int
    entity = Person
    label = "New Jersey UI base weeks"
    unit = "week"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        # § 43:21-19(c)(1) and (t)(3)
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=124",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=138",
        "https://www.nj.gov/labor/myunemployment/before/about/who/alternatebaseyears.shtml",
        "https://www.nj.gov/labor/ea/employer-services/rate-info/",
        # N.J.A.C. 12:17-5.4
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=70",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
