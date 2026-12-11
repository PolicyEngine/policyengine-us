from policyengine_us.model_api import *


class mn_subtractions_included_in_amt(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Minnesota subtractions also subtracted from alternative minimum taxable income"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    documentation = (
        "Minnesota subtractions from federal adjusted gross income that "
        "Schedule M1MT also subtracts from alternative minimum taxable "
        "income and that PolicyEngine does not calculate, entered as a "
        "positive amount. In 2026 these are Schedule M1M lines 19 to 21, "
        "23 to 25, 30, 32 and 35 to 39, Schedule M1MB line 13 (M1MT line "
        "16) and Schedule M1MB lines 14, 15, 18, 19, 20, 22 and 23 (M1MT "
        "line 18), for example the critical access dental clinic student "
        "loan subtraction (M1M line 35). Enter these amounts here and not in "
        "mn_other_subtractions; this amount counts as a regular subtraction "
        "too."
    )
    reference = (
        # 290.091, subd. 2(a), clause (iv) lists the 290.0132 subdivisions.
        "https://www.revisor.mn.gov/statutes/cite/290.091#stat.290.091.2",
        # 2026 Schedule M1MT, lines 16 and 18 and line 18 instructions
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1mt-26.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1mt-26.pdf#page=2",
        # 2026 Schedule M1M, lines 13-43
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=2",
    )
