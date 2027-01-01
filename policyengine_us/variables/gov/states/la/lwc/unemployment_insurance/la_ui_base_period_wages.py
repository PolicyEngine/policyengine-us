from policyengine_us.model_api import *


class la_ui_base_period_wages(Variable):
    documentation = """
    Gross wages for insured work paid in the base period, the first four of the
    last five completed calendar quarters before the benefit year begins
    (R.S. 23:1472(4)).
    - Insured work is work that Louisiana's unemployment insurance law covers.
      On a claim based on federal civilian or qualifying military service, also
      include the service assigned to Louisiana (5 U.S.C. §§ 8502(b) and
      8521(b); la_ui says which military amount to enter). On a combined-wage
      claim that Louisiana pays, also include the base-period wages that other
      states transfer (20 C.F.R. § 616.8(a)).
    - Wages count when paid. They count when earned if the employer did not pay
      them as its contract or usual practice required, or if the claimant would
      have qualified had they been paid when earned (R.S. 23:1598).
    - Vacation and holiday pay and WARN Act payments are wages. Dismissal pay
      is too, unless the employer was not legally required to pay it
      (R.S. 23:1472(20)).
    - Do not leave wages out because an earlier claim came first. Base periods
      of claims a year apart do not overlap.
    - Leave out wages the state cancelled for misconduct that impaired a right
      of the employer, damaged or misappropriated its property, or damaged its
      reputation (R.S. 23:1601(2)(c)). Leave out wages from an employer that
      became subject to the law on or after the day the benefit year began
      (R.S. 23:1600(5)).

    Follow the same rules in la_ui_high_quarter_wages. For a claim that
    continues past January 1, leave both out for the new year and enter the
    day the benefit year began as a negative number (la_ui says why). This is a
    direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Louisiana UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83555",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83611",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
