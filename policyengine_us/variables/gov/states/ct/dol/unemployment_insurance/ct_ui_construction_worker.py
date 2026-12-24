from policyengine_us.model_api import *


class ct_ui_construction_worker(Variable):
    documentation = """
    Whether the claimant is a construction worker under Conn. Gen. Stat.
    § 31-231a(a), whose benefit rate uses the highest quarter's wages alone.
    The administrator identifies construction workers by the National Council
    on Compensation Insurance classification codes that employers report
    (§ 31-231a(c)). PolicyEngine cannot derive this from annual data, so this
    is a direct input rather than a computed value. Defaults to false.
    """

    value_type = bool
    entity = Person
    label = "Connecticut UI construction worker"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231a",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
