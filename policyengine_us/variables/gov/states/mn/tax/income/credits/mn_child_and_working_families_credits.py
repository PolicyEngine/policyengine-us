from policyengine_us.model_api import *


class mn_child_and_working_families_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and working families credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.4",
        "https://www.revisor.mn.gov/statutes/cite/290.0671",
        "https://www.revenue.state.mn.us/sites/default/files/2025-01/m1cwfc-23.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=2",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Minnesota combines the child tax credit (Minn. Stat. 290.0661) and
        # the working family credit (Minn. Stat. 290.0671) into one credit
        # that phases out jointly (Schedule M1CWFC, line 15). Both components
        # are zero for filers ineligible for the working family credit, such
        # as those restricted from claiming the federal EIC.
        maximum = tax_unit("mn_cwfc_maximum", period)
        phase_out = tax_unit("mn_cwfc_phase_out", period)
        return max_(0, maximum - phase_out)
