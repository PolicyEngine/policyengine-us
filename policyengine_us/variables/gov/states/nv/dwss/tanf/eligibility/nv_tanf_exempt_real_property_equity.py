from policyengine_us.model_api import *


class nv_tanf_exempt_real_property_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Real property equity exempt from Nevada TANF resources"
    documentation = (
        "Enter the part of Nevada TANF real property equity that is exempt this month. "
        "For an approved good-faith sale under Form 2651, enter the property's exempt "
        "equity for the approved months only, up to six months."
    )
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    defined_for = StateCode.NV
    # PDF pages 12–13, sections A-542.1 through A-542.4.
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-500-resources-nov-24-ada.pdf#page=12"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Large property balances must retain cents before exemptions are deducted.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # An approved amount applies only to the month for which it was entered.
        return 0
