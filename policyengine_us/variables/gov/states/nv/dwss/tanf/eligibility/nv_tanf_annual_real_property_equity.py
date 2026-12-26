from policyengine_us.model_api import *


class nv_tanf_annual_real_property_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Annual balance of real property equity available to the Nevada TANF unit"
    documentation = (
        "Use only when the unit's available equity is constant throughout the year. "
        "Under A-513–514 and A-542, subtract secured debt and normal sale costs "
        "for each property, floor at zero, and sum only the unit's legally available "
        "shares. Include rentals once and exclude the usual home and qualifying "
        "contiguous land. Report temporary exemptions separately each month. "
        "A monthly balance, including zero, overrides this amount."
    )
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK
    defined_for = StateCode.NV
    # PDF pages 2, 7, and 11, sections A-513–514, A-534–535.1, and A-542.
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-500-resources-nov-24-ada.pdf#page=2"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Large property balances must retain cents before exemptions are deducted.
        self.dtype = np.float64
