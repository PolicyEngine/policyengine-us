from policyengine_us.model_api import *


class ct_ui_second_high_quarter_wages(Variable):
    documentation = """
    Total wages paid in the claimant's second-highest base-period quarter,
    per Conn. Gen. Stat. § 31-231a(b)(1), which averages the two highest
    quarters. "Total wages" include the cash value of noncash pay, but not
    noncash pay for agricultural labor or domestic service (§ 31-222(b)(1)).
    With wages in only one quarter this is zero, and the high quarter is
    averaged with zero.

    Leave out any quarter "previously used to establish a prior valid benefit
    year" (§ 31-230(a)). ct_ui_base_period_wages says which wages to enter,
    including federal service, dismissal payments and noncash pay, and which to
    leave out.

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it through the
    household calculator or a reform. Defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231a",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-230",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-222",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
