from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hud.hud_max_subsidy import (
    payment_standards_by_month,
)


class hud_hap(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD housing assistance payment"
    unit = USD
    documentation = "HUD housing assistance payment"
    definition_period = YEAR
    reference = (
        "https://www.hud.gov/sites/dfiles/PIH/documents/HCV_Guidebook_Calculating_Rent_and_HAP_Payments.pdf",
        "https://www.law.cornell.edu/cfr/text/24/982.505#b",
    )

    def formula(spm_unit, period, parameters):
        ttp = spm_unit("hud_ttp", period)
        gross_rent = spm_unit("hud_gross_rent", period)
        cap = spm_unit("hud_max_subsidy", period)
        # An entered maximum subsidy caps the year's payment.
        if has_input_for_period(spm_unit.simulation, "hud_max_subsidy", period):
            return max_(0, min_(cap, gross_rent - ttp))
        # Each month pays the lower of the standard and the gross rent, less
        # the tenant payment (24 CFR 982.505(b)).
        payments = [
            max_(0, min_(standard, gross_rent) - ttp)
            for standard in payment_standards_by_month(spm_unit, period, parameters)
        ]
        # The monthly payments never add up to more than the maximum subsidy, unless a
        # reform changes it.
        return min_(cap, np.mean(payments, axis=0, dtype=float))
