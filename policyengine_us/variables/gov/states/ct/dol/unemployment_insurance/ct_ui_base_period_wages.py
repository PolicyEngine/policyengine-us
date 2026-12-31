from policyengine_us.model_api import *


class ct_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid to the claimant by covered employers during the base
    period, used in the monetary eligibility test of Conn. Gen. Stat.
    § 31-235(a)(3). The base period is the first four of the last five
    completed calendar quarters (§ 31-230(a)).
    - Leave out any quarter "previously used to establish a prior valid benefit
      year" (§ 31-230(a)). This can come up when the earlier claim used the
      alternative base period.
    - Leave out wages that only another state's law covers. They count toward
      the separate test for a later benefit year, which ct_ui describes.
    - Include dismissal payments, such as severance. They are part of "total
      wages" (§ 31-222(b)(1)), though ct_ui leaves them out of that separate
      test.
    - Include the cash value of noncash pay, but leave out noncash pay for
      agricultural labor or domestic service (§ 31-222(b)(1)).
    - On a claim based on federal civilian or military service, include the
      base-period service assigned to Connecticut, as if a covered employer had
      paid for it (5 U.S.C. §§ 8502(b) and 8521(b)). ct_ui says which military
      amount to enter.

    Follow the same rules in ct_ui_high_quarter_wages and
    ct_ui_second_high_quarter_wages. PolicyEngine cannot derive quarterly wages
    from annual data, so this is a direct input rather than a computed value;
    populate it through the household calculator or a reform. Defaults to zero,
    so it is inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-235",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-230",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-222",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
