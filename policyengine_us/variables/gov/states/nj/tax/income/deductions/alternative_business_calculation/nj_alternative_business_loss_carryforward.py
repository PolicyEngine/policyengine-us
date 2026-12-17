from policyengine_us.model_api import *


class nj_alternative_business_loss_carryforward(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey alternative business loss carryforward"
    unit = USD
    documentation = (
        "The alternative business loss carried into this year from the "
        "prior year's Schedule NJ-BUS-2 (line 12), entered as a positive "
        "amount. It goes on line 5b of this year's schedule. A loss can be "
        "carried forward for 20 taxable years."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-9(a) and (b)
        "https://pub.njleg.state.nj.us/Bills/2010/PL11/60_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
        # 2026 Schedule NJ-BUS-2, lines 5b and 12
        "https://www.nj.gov/treasury/taxation/pdf/current/resbus2.pdf#page=1",
        # 2026 NJ-1040 instructions, line 35
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=26",
    )
    defined_for = StateCode.NJ
