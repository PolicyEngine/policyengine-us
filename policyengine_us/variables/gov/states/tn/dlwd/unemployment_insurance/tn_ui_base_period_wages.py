from policyengine_us.model_api import *


class tn_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid in the base period of the claim being
    modeled. The model tests them against 40 times the weekly benefit amount
    and tests the part outside the high quarter (§ 50-7-301(d)(3)(B) and (C)).
    - Base period: the first four of the last five completed calendar quarters
      before the benefit year. If the first of those five was in the base
      period of the claimant's previous benefit year, use the last four
      completed quarters instead. For a claimant who received workers'
      compensation for temporary total disability, use the last four completed
      quarters of work before the disability, which can reach quarters that an
      earlier claim used (Tenn. Code Ann. § 50-7-218).
    - An earlier Tennessee claim: include pay from before its benefit year
      began if that pay falls in this base period, even though it does not
      count toward the § 50-7-302(b)(1) test that tn_ui explains.
    - Insured work: work that Tennessee's unemployment insurance law covers. On
      a claim based on federal civilian or military service, include the
      service assigned to Tennessee; tn_ui says which military amount to enter.
      On a combined-wage claim that Tennessee pays, include the wages
      transferred to it (20 C.F.R. § 616.8(a)).
    - Amounts: gross pay, past the taxable wage base too (§ 50-7-213(a)). Put
      back pay in the period it was awarded for (§ 50-7-303(e)(1)).
    - Seasonal work: § 50-7-306(d)(1) leaves pay for an active season out of
      the base period for weeks in the inactive season, if the claimant has
      reasonable assurance of working for the seasonal employer in the next
      one. Leave it out only then.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes.

    PolicyEngine cannot derive base-period wages from annual data, so this is a
    direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Tennessee UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TN
    reference = (
        "https://capitol.tn.gov/Bills/108/AmendmentPacks/2013-4-16_S_regular.pdf#page=41",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=292",
        "https://lwdsupport.tn.gov/hc/en-us/articles/26108844265235-My-Monetary-Determination-letter-shows-a-base-period-What-is-a-base-period-and-how-does-it-affect-my-claim",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-218/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-213/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-303/",
        "https://codes.findlaw.com/tn/title-50-employer-and-employee/tn-code-sect-50-7-306/",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
    )
