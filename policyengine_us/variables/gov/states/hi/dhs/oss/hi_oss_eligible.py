from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    left_out_in_public_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.hi.dhs.oss.hi_oss_living_arrangement import (
    HIOSSLivingArrangement,
)


def _hi_oss_standard(person, period, parameters):
    # SI 01320.430 D.2 uses the higher schedule for the deemed budget.
    # The claimant-only budget always uses the effective individual amount.
    amount = person("hi_oss_payment_amount", period)
    arrangement = person("hi_oss_living_arrangement", period)
    couple = parameters(period).gov.states.hi.dhs.oss.payment.couple.amount[arrangement]
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    return where(deeming & (amount > 0), max_(amount, couple), amount)


def _temporary_couple_income(person, period, parameters):
    # SI 02005.050 B.3: combine before applying one set of exclusions.
    earned = person("ssi_earned_income", period) - person(
        "ssi_blind_or_disabled_working_student_exclusion_monthly", period
    )
    unearned = person("ssi_unearned_income", period) + person(
        "ssi_in_kind_support_and_maintenance_monthly", period
    )
    return _apply_ssi_exclusions_monthly(
        _ssi_couple_total(person, period.this_year, max_(earned, 0)),
        _ssi_couple_total(person, period.this_year, unearned),
        parameters,
        period,
    )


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
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#e",
    )

    def formula(person, period, parameters):
        is_eligible = person("is_ssi_eligible", period)
        arrangement = person("hi_oss_living_arrangement", period)
        in_qualifying_facility = (
            arrangement != HIOSSLivingArrangement.NONE
        ) & ~left_out_in_public_facility(person, period)
        amounts = parameters.gov.states.hi.dhs.oss.payment.individual.amount
        if amounts.NONE(period) is None:
            # The payment amounts start in January 2011 in the model. Without them
            # the income tests below can't be made.
            return is_eligible & in_qualifying_facility
        # Hawaii code Z excludes federal living arrangement B.
        federal_la = person("ssi_federal_living_arrangement", period)
        excluded = federal_la == federal_la.possible_values.ANOTHER_PERSONS_HOUSEHOLD
        in_medicaid_facility = (
            arrangement == HIOSSLivingArrangement.MEDICAID_INSTITUTION
        )

        countable = person("ssi_countable_income_monthly", period)
        deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        joint = person("hi_oss_couple_rate_applies", period)
        federal = parameters(period).gov.ssa.ssi.amount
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
        standard = _hi_oss_standard(person, period, parameters)
        below_ceiling = countable < federal_rate + standard

        # SI 02005.001 D.1.b and SI 02005.050 B.3: passing the joint
        # federal test preserves eligibility during a temporary absence.
        # Individual payment budgets and the facility cap still apply.
        temporary = (
            in_medicaid_facility
            & person("hi_oss_temporary_facility_absence", period)
            & person("ssi_claim_is_joint", period.this_year)
            & ~person("ssi_couple_computation_applies", period)
        )
        if np.any(temporary):
            combined = _temporary_couple_income(person, period, parameters)
            below_ceiling = below_ceiling | (temporary & (combined <= federal.couple))

        # SI 01320.150 B.1 and SI 01320.430 D require an independent
        # shelter valuation and exclusions for the individual comparison.
        own_balance = person("uncapped_ssi_without_spousal_deeming", period)
        own_balance = own_balance + where(
            in_medicaid_facility, federal.individual - federal.medical_facility, 0
        )
        below_own_ceiling = own_balance + person("hi_oss_payment_amount", period) > 0
        return (
            is_eligible
            & in_qualifying_facility
            & ~excluded
            & below_ceiling
            & (~deeming | below_own_ceiling)
        )
