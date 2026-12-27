from policyengine_us.model_api import *
from microdf import MicroSeries


class spm_unit_income_decile(Variable):
    value_type = int
    entity = SPMUnit
    label = "Income decile"
    documentation = "The income decile of the SPM unit, person-weighted and using OECD-equivalised net income"
    definition_period = YEAR

    def formula(spm_unit, period, parameters):
        income = spm_unit("spm_unit_oecd_equiv_net_income", period)
        weights = spm_unit("spm_unit_weight", period) * spm_unit.nb_persons()
        if weights.sum(dtype=float) == 0:
            return np.zeros_like(income, dtype=int)
        return MicroSeries(income, weights=weights).decile_rank()
