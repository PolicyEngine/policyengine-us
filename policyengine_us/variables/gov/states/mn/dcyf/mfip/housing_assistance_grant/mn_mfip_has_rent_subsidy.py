from policyengine_us.model_api import *


class mn_mfip_has_rent_subsidy(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family has a federal rent subsidy"
    documentation = (
        "An entered voucher or public housing, or housing assistance that the "
        "model itself gives the family. The model takes it as paid by the federal "
        "housing department. MFIP doesn't count a subsidy that isn't: enter "
        "mn_mfip_reported_rent_subsidy_exemption as EXEMPT for a family with one."
    )
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        entered = spm_unit("receives_housing_assistance", period) | spm_unit.household(
            "is_in_public_housing", period
        )
        calculated = spm_unit("mn_mfip_calculated_rent_subsidy", period)
        return entered | (calculated > 0)
