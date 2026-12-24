from policyengine_us.model_api import *


class nj_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid in the standard base year: the first four of the last five
    completed calendar quarters before the benefit year (N.J.S.A.
    43:21-19(c)(1)).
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
      latest quarters can also be in this base year. Whether wages beyond what
      that claim required can be used again is not settled; the model counts
      whatever is entered. Include other pay from before the earlier benefit
      year began, even though it does not count toward the later-year test.
    - For a claim that continues past January 1, enter the same amount again
      for the new year. Left out, it grows with incomes, which can change the
      weekly benefit rate and the base-year test.

    The alternative base years of § 43:21-19(c)(1) are not modeled. This direct
    input cannot be derived from annual data and defaults to 0.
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
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=127",
        # N.J.A.C. 12:17-5.4
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=70",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
