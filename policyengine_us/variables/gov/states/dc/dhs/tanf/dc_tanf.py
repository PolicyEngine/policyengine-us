from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.work_requirement.dc_tanf_work_sanction import (
    family_sanction,
)


class dc_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-208.04",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.51",
    )
    defined_for = "dc_tanf_eligible"

    def formula(spm_unit, period, parameters):
        standard_payment = spm_unit("dc_tanf_standard_payment", period)
        countable_income = spm_unit("dc_tanf_countable_income", period)
        benefit = max_(standard_payment - countable_income, 0)
        sanction_rate = spm_unit("dc_tanf_work_sanction_rate", period)
        payment = benefit * (1 - sanction_rate)
        # The payment is rounded down to the dollar (§ 4-208.04). Two thirds of an
        # enrolled family's earnings are left out, so a third of a cent is real. Round
        # to a tenth of a cent first, so that float32 noise can't cost a dollar. The
        # grant drops its cents before a work sanction is taken off, too (ESA Policy
        # Manual, part VI, 8.5).
        grant = max_(
            standard_payment.astype(np.float64) - countable_income.astype(np.float64),
            0,
        )
        check = np.floor(np.round(grant, 3))
        exact = check * (1 - np.round(sanction_rate.astype(np.float64), 6))
        whole_dollars = np.floor(np.round(exact, 3))
        # A cut that the model only infers isn't a payment that D.C. worked out. It
        # keeps its amount, not rounded, until dc_tanf_work_sanction is entered.
        sanction = family_sanction(spm_unit, period)
        inferred_cut = (sanction_rate > 0) & (
            sanction != sanction.possible_values.IMPOSED
        )
        paid = where(inferred_cut, payment, whole_dollars)
        # Nothing is paid if "the benefit check prior to adjustments is less than $10"
        # (§ 4-205.51). That is the grant in whole dollars before a work sanction is
        # taken off. The family stays eligible for TANF.
        minimum = parameters(period).gov.states.dc.dhs.tanf.minimum_payment
        return where(check < minimum, 0, paid)
