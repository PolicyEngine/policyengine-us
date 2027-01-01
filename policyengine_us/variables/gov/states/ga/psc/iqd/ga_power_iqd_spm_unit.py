from policyengine_us.model_api import *


class ga_power_iqd_spm_unit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Georgia Power bill discount applied to this SPM unit's electricity charges"
    defined_for = StateCode.GA
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf"
    )

    def formula(spm_unit, period, parameters):
        charge = max_(0, spm_unit("pre_subsidy_electricity_expense", period))
        # Allocate the capped discount among units with positive charges.
        first_member = spm_unit.members_position == 0
        total = spm_unit.household.sum(spm_unit.project(charge) * first_member)
        share = np.divide(charge, total, out=np.zeros_like(charge), where=total > 0)
        return share * spm_unit.household("ga_power_iqd", period)
