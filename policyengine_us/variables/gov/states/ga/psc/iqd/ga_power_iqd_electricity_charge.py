from policyengine_us.model_api import *


class ga_power_iqd_electricity_charge(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    unit = USD
    label = "Household electricity charges available for the Georgia Power discount"
    defined_for = StateCode.GA
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf"
    )

    def formula(household, period, parameters):
        spm_unit = household.members.spm_unit
        charge = max_(0, spm_unit("pre_subsidy_electricity_expense", period))
        # The source expense is per SPM unit. Count each unit's bill once.
        return household.sum(charge / spm_unit.nb_persons())
