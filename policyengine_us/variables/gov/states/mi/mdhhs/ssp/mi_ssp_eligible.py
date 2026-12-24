from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    ssi_before_combined_limit,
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
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=4",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=2",
    )

    def formula(person, period, parameters):
        # MDHHS-administered categories (Independent Living and Household
        # of Another) require an actual regular federal SSI check per BEM
        # 660.
        # SSA-administered Adult Foster Care (Domiciliary, Personal) and
        # Home for the Aged/Institution categories use categorical
        # eligibility plus the spillover reduction in mi_ssp_person, per
        # the SSA baseline: countable income deducts from federal SSI
        # first, and any remaining countable income reduces the state
        # supplement.
        # POMS SI 02302.010 B.2.a lists Michigan among the States that
        # supplement section 1619(a) payments, so a person who is SSI disabled
        # only through section 1619(a) qualifies here like any other SSI
        # recipient. BEM 660's "SSPs are not issued for 1619 Recipients"
        # defines them as people whose income is too high for an SSI cash
        # grant, which describes section 1619(b) status; those people have no
        # SSI payment and fail the gates below.
        category = person("mi_ssp_payment_category", period)
        is_strict_category = (category == MISSPLivingArrangement.INDEPENDENT_LIVING) | (
            category == MISSPLivingArrangement.HOUSEHOLD_OF_ANOTHER
        )
        receives_ssi = (ssi_before_combined_limit(person, period, "ssi") > 0) | person(
            "receives_ssi", period
        )
        is_ssi_eligible = person("is_ssi_eligible", period)
        arrangement_gate = where(
            is_strict_category,
            receives_ssi,
            is_ssi_eligible,
        )
        in_qualifying_arrangement = category != MISSPLivingArrangement.NONE
        return arrangement_gate & in_qualifying_arrangement
