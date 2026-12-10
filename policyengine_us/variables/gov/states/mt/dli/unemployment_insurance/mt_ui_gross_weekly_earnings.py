from policyengine_us.model_api import *


class mt_ui_gross_weekly_earnings(Variable):
    """Gross wages earned in a week of partial unemployment, used for the
    partial payment under MCA 39-51-2202 and the earnings limit under
    39-51-2101(1)(b)(ii). Stored at the annual definition period but holds a
    single WEEKLY figure, assumed constant across every payable week. This is
    a direct input PolicyEngine cannot derive from annual data; populate via
    test fixtures or reform. Defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Montana UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0020/0390-0510-0220-0020.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0010/0390-0510-0210-0010.html",
    )
