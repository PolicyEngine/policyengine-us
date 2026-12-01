from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.states.hi.dhs.oss.hi_oss_living_arrangement import (
    HIOSSLivingArrangement,
)


def _below_income_ceiling(income, ceiling):
    # Countable income at the ceiling can land one step lower in float32.
    cutoff = np.nextafter(ceiling.astype(income.dtype), -np.inf)
    return income < cutoff


class hi_oss_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether the person is eligible for Hawaii OSS"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415200SF",
        "https://secure.ssa.gov/POMS.NSF/lnx/0501415057",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005001",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501320430",
    )

    def formula(person, period, parameters):
        is_eligible = person("is_ssi_eligible", period)
        arrangement = person("hi_oss_living_arrangement", period)
        in_qualifying_facility = arrangement != HIOSSLivingArrangement.NONE
        in_medicaid_facility = (
            arrangement == HIOSSLivingArrangement.MEDICAID_INSTITUTION
        )

        countable = person("ssi_countable_income_monthly", period)
        deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        joint = person("hi_oss_couple_rate_applies", period)
        federal = parameters(period).gov.ssa.ssi.amount
        rates = parameters(period).gov.states.hi.dhs.oss.payment
        individual_rate = rates.individual.amount[arrangement]
        couple_rate = rates.couple.amount[arrangement]

        # A Medicaid facility limits payment while eligibility uses the full FBR.
        federal_rate = where(
            in_medicaid_facility,
            where(
                deeming,
                federal.couple,
                where(joint, federal.couple / 2, federal.individual),
            ),
            person("ssi_amount_if_eligible", period),
        )
        supplement_rate = where(
            deeming,
            max_(individual_rate, couple_rate),
            person("hi_oss_payment_amount", period),
        )
        below_ceiling = _below_income_ceiling(countable, federal_rate + supplement_rate)

        # Deeming also requires eligibility on the claimant's own income.
        own_income = max_(
            countable
            - person("ssi_income_deemed_from_ineligible_spouse_monthly", period),
            0,
        )
        own_federal_rate = where(
            in_medicaid_facility,
            federal.individual,
            ssi_living_arrangement_amount(
                person, period, parameters, federal.individual
            ),
        )
        below_own_ceiling = _below_income_ceiling(
            own_income, own_federal_rate + individual_rate
        )
        return (
            is_eligible
            & in_qualifying_facility
            & below_ceiling
            & (~deeming | below_own_ceiling)
        )
