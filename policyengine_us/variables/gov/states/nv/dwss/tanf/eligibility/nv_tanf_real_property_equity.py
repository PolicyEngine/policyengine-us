from policyengine_us.model_api import *


class nv_tanf_real_property_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Real property equity available to the Nevada TANF unit"
    documentation = (
        "Sum the unit's available equity in each property, flooring each property at "
        "zero. Include rental equity once and exclude the usual home and qualifying "
        "contiguous land. Enter zero to override the annual balance. Missing "
        "months use nv_tanf_annual_real_property_equity for this unit, which "
        "defaults to zero. Household net balances are insufficient under A-542."
    )
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.NV
    # PDF pages 2, 7, and 11, sections A-513, A-534, A-535.1, and A-542.
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-500-resources-nov-24-ada.pdf#page=7"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Large property balances must retain cents before exemptions are deducted.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # Use the annual unit balance in months without a reported amount.
        return -1
