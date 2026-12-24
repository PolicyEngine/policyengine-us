from policyengine_us.model_api import *


class nv_ui_gross_weekly_earnings(Variable):
    documentation = """
    Remuneration payable to the person for a week of less than full-time
    work, before taxes and other deductions. NRS 612.185(1) uses it to decide
    whether the person is unemployed that week and NRS 612.350(1) reduces the
    weekly benefit by 66 2/3 percent of it.

    Stored at the annual definition period but holds a single WEEKLY figure:
    the remuneration in a representative week of the weeks_unemployed, which
    count weeks of unemployment as NRS 612.185(1) defines them. The model
    applies it to each week included in the annual calculation. NRS 612.350
    computes each week's benefit from that week's remuneration and floors it,
    so weeks with different earnings can sum to a different total than their
    average gives: with a $400 weekly benefit amount, weeks with $0 and $151
    of earnings pay $400 + $299 = $699, while two weeks at the $75.50 average
    pay 2 x $349 = $698. Week-by-week earnings and work status are not
    modeled.

    PolicyEngine cannot derive weekly earnings during a claim from annual
    data, so this is a direct input rather than a computed value; populate it
    through test fixtures or a reform. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Nevada UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NV
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec185",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
    )
