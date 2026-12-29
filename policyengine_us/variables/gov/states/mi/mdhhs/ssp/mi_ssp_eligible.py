from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ssp._mi_ssp_budget import (
    care_balance,
    has_care_cutoff,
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
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005030",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/248.pdf#page=2",
        "https://www.ecfr.gov/current/title-20/section-416.2025#p-416.2025(b)(4)",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005001",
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
        # The amount variables themselves depend on eligibility.
        p = parameters(period).gov.states.mi.mdhhs.ssp.payment
        balance = care_balance(
            person, period, p.individual[category], p.couple[category]
        )
        # Annual wages divided into months can land one float32 step below
        # an exact cutoff. A supplied monthly budget has no such conversion.
        supplied = has_input_for_period(
            person.simulation, "ssi_countable_income_monthly", period
        ) or has_input_for_period(person.simulation, "uncapped_ssi", period)
        income = person("ssi_countable_income_monthly", period)
        tolerance = 0 if supplied else np.spacing(income)
        return eligible & (~has_care_cutoff(category) | (balance > tolerance))
