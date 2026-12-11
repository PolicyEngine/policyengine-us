from policyengine_us.model_api import *


class ct_ui_base_period_wages(Variable):
    """Total wages paid to the claimant by covered employers during the base
    period, used in the monetary eligibility test of Conn. Gen. Stat.
    § 31-235(a)(3). The base period is the first four of the last five
    completed calendar quarters (§ 31-230(a)). PolicyEngine cannot derive
    quarterly wages from annual data, so this is a direct input rather than a
    computed value; populate it through the household calculator or a reform.
    Defaults to zero, so it is inert in microsimulation until supplied.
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
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
