from policyengine_us.model_api import *


class ct_ui_high_quarter_wages(Variable):
    """Total wages paid in the claimant's highest base-period quarter, per
    Conn. Gen. Stat. § 31-231a(a)(1) and (b)(1). "Total wages" are all
    remuneration for employment and dismissal payments (§ 31-222(b)(1)). The
    base period is the first four of the last five completed calendar quarters
    (§ 31-230(a)). PolicyEngine cannot derive quarterly wages from annual
    data, so this is a direct input rather than a computed value; populate it
    through the household calculator or a reform. Defaults to zero, so it is
    inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231a",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
