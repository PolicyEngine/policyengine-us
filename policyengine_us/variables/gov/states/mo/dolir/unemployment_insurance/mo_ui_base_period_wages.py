from policyengine_us.model_api import *


class mo_ui_base_period_wages(Variable):
    documentation = """
    Total covered wages paid in the regular base period of the claim being
    modeled, the two highest quarters included. The base period is the first
    four of the last five completed calendar quarters before the benefit year
    starts (RSMo § 288.030.1(2)). For a later claim, use the new claim's base
    period, not the earlier one's.
    - Covered wages are pay for work that Missouri's unemployment insurance law
      covers. mo_ui lists what the law leaves out.
    - Leave out wages from an employer that first became subject to Missouri's
      law on or after the day this claim's benefit year began (§ 288.060.4).
    - A claimant with an earlier benefit year: include wages in these quarters
      from before that claim was filed. The model applies the law's limit on
      using them in mo_ui_meets_requalifying_test.
    - Federal civilian or military service: on a claim based on it, include the
      service assigned to Missouri. mo_ui says which military amount to enter.
    - Combined-wage claims: include other states' wages combined into this
      claim. Leave out wages that a state already used to set up a benefit year
      on a combined-wage claim (20 C.F.R. § 616.10).
    - Severance or termination pay in the base period: the claimant may keep it
      in the quarter in which it was paid or spread it equally over the four
      quarters (§ 288.060.4). Enter all the base-period inputs the way the
      claimant chose.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can change the
      result.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Missouri UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.030",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.034",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33833&section=288.036",
        "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
        "https://www.law.cornell.edu/cfr/text/20/616.10",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
