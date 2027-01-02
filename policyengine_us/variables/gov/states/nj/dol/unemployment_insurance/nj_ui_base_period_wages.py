from policyengine_us.model_api import *


class nj_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid in the base year that applies to the claim (N.J.S.A.
    43:21-19(c)(1)). Take the first of these in which the claimant has 20 base
    weeks or wages of the alternative earnings amount ($15,500 in 2026, $16,000
    in 2027; § 43:21-4(e)(4)):
    1. The regular base year: the first four of the last five completed
       calendar quarters before the benefit year.
    2. The first alternative base year: the last four completed calendar
       quarters before the benefit year.
    3. The second alternative base year: the last three completed calendar
       quarters and the part of the current quarter before the benefit year
       begins, normally on the Sunday of the week the claim was filed (N.J.A.C.
       12:17-4.2(a)).

    Count nj_ui_base_weeks in the same base year. The model does not choose
    between the three or check the choice. For example, a claimant paid $1,000
    a week from July 7 to December 26, 2025 files in the week of January 4,
    2026. The regular base year ends September 30, 2025 and holds too few weeks
    and too little pay. Calendar 2025, the first alternative, holds 25 base
    weeks: enter $25,000 here and 25 there.
    - No free choice: a claimant who qualifies on one base year uses it, even
      if a later one on the list would pay more. NJDOL says "You can't pick and
      choose which time periods you want to use to qualify."
    - When an alternative base year does not help: it is only for too few base
      weeks or too little pay. It cannot be used if the claimant falls short
      because wages were taken away for gross misconduct, or because of being a
      corporate officer or owner or employed by a school (N.J.A.C. 12:17-5.3).
      Nor does it cure a failure of the test for a later benefit year (see
      nj_ui).
    - Include wages from every employer in those quarters, weeks below the
      base-week amount included: § 43:21-19(u) divides total base-year wages by
      base weeks, and § 43:21-4(e)(4)(B) tests total remuneration against the
      alternative earnings amount.
    - Leave out pay for work that is not employment under § 43:21-19(i),
      self-employment included. Federal service is different: on a claim based
      on it, include the service assigned to New Jersey (5 U.S.C. §§ 8502(b)
      and 8521(b)). nj_ui says which military amount to enter.
    - Other states' wages: on a combined-wage claim that New Jersey pays,
      include the base-year wages transferred to it (20 C.F.R. § 616.8(a)).
    - Leave out wages that an earlier valid claim required: they "cannot be
      used again to establish any future claim(s)" (N.J.A.C. 12:17-5.4(a)).
      This matters mainly after a claim on an alternative base year, whose
      latest quarters can also be in this base year. If that claim needed wages
      from the last quarter completed before it, all wages paid in that quarter
      are used up. If it needed wages from the quarter it was filed in, only
      those paid before its date are (N.J.A.C. 12:17-5.4(b)-(c)). Whether other
      wages beyond what that claim required can be used again is not settled;
      the model counts whatever is entered. Take used wages out first, then see
      which base year applies; that order is the model's reading. Include other
      pay from before the earlier benefit year began, even though it does not
      count toward the later-year test.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the weekly benefit rate and the base-year test.

    The base years set by a disability (§ 43:21-19(c)(2)-(3)) are not modeled.
    This direct input cannot be derived from annual data and defaults to 0.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=18",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=123",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=124",
        "https://www.nj.gov/labor/myunemployment/before/about/who/alternatebaseyears.shtml",
        "https://nj.gov/labor/myunemployment/assets/pdfs/PR-94.pdf#page=13",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=127",
        # N.J.A.C. 12:17-4.2, 5.2, 5.3 and 5.4
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-4-2",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-5-2",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-5-3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-12-17-5-4",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=70",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
