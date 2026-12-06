from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_couple_eligible import (
    _mi_ssp_couple_eligible,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_living_arrangement import (
    MISSPLivingArrangement,
)


class mi_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Michigan SSP eligible"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/248.pdf#page=2",
        "https://www.ecfr.gov/current/title-20/section-416.2025#p-416.2025(b)(4)",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005001",
    )

    def formula(person, period, parameters):
        # MDHHS-administered categories require regular federal SSI receipt.
        # We don't track section 1619 working-disabled status at the moment.
        category = person("mi_ssp_payment_category", period)
        is_strict_category = (category == MISSPLivingArrangement.INDEPENDENT_LIVING) | (
            category == MISSPLivingArrangement.HOUSEHOLD_OF_ANOTHER
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        is_ssi_eligible = person("is_ssi_eligible", period)
        arrangement_gate = where(
            is_strict_category,
            receives_ssi,
            is_ssi_eligible,
        )
        in_qualifying_arrangement = category != MISSPLivingArrangement.NONE
        return arrangement_gate & in_qualifying_arrangement

    def formula_2016(person, period, parameters):
        eligible = mi_ssp_eligible.formula(person, period, parameters)
        category = person("mi_ssp_payment_category", period)
        has_combined_cutoff = (
            (category == MISSPLivingArrangement.DOMICILIARY_CARE)
            | (category == MISSPLivingArrangement.PERSONAL_CARE)
            | (category == MISSPLivingArrangement.HOME_FOR_AGED)
        )
        # Choose the rate before the income test so a couple is tested jointly.
        couple = _mi_ssp_couple_eligible(
            person, period, category, person("is_ssi_eligible", period)
        )
        p = parameters(period).gov.states.mi.mdhhs.ssp.payment
        supplement = where(couple, p.couple[category] / 2, p.individual[category])

        federal_amount = person("ssi_amount_if_eligible", period)
        uncapped_ssi = person("uncapped_ssi", period)
        # Excess income must be below the supplement. Treat a difference of
        # one float32 step at the combined rate as equality.
        combined_rate = (federal_amount + supplement).astype(np.float32)
        below_cutoff = uncapped_ssi + supplement > np.spacing(combined_rate)
        return eligible & (~has_combined_cutoff | below_cutoff)
