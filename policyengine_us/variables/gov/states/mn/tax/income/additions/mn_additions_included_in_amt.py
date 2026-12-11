from policyengine_us.model_api import *


class mn_additions_included_in_amt(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota additions also added to alternative minimum taxable income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    documentation = (
        "Minnesota additions to federal adjusted gross income that Schedule "
        "M1MT line 4 also adds to alternative minimum taxable income, entered "
        "as a positive amount: the additions under Minn. Stat. 290.0131, "
        "subdivisions 9, 10 and 16 and, from 2026, subdivisions 21 to 26. "
        "In 2026 these are Schedule M1M lines 7, 8 and 9 and Schedule M1MB "
        "lines 1, 4, 5, 7 and 8. Enter these amounts here and not in "
        "mn_other_additions; this amount counts as a regular addition too."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.091#stat.290.091.2",
        # Laws 2026, ch. 128, art. 1, sec. 27, amending 290.091, subd. 2(a)(6)
        "https://www.revisor.mn.gov/laws/2026/0/Session+Law/Chapter/128/",
        # 2026 Schedule M1MT, line 4 instructions
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1mt-26.pdf#page=2",
        # 2026 Schedule M1M, lines 7-9
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=1",
    )
