from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    federal_supplement_payment,
    ssi_state_supplement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.states.nj.njdhs.ssp.nj_ssp_living_arrangement import (
    spouse_declines_ssi,
)


class nj_ssp(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "New Jersey State Supplementary Payment"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NJ
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#j",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415025NY",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430#c",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430#d",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/nj.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ssp.amount
        declines = spouse_declines_ssi(person, period)
        joint = person("ssi_couple_computation_applies", period) & ~declines
        arrangement = person("nj_ssp_living_arrangement", period)
        # NOTE: The shared helper averages the couple rates of spouses in
        # different arrangements. SSA treats spouses who enter an institution
        # as two individuals after the month of change (SI NY01415.025), so
        # such couples need explicit marital-unit inputs.
        # NOTE: The individual rate exceeds the couple rate for codes B and C,
        # so a claim with deemed spousal income uses the higher individual
        # rate (SI 01320.430 D.2.c).
        # NOTE: Every rate except the Medicaid-facility rate includes the
        # state's Lifeline utility payment (SI 01415.058 J.1); issue 10230
        # tracks counting it net of the Lifeline in New Jersey LIHEAP.
        payment = ssi_state_supplement(
            person,
            period,
            parameters,
            p.individual[arrangement],
            p.couple[arrangement],
            joint=joint,
        )
        # SI 01415.058 J.1 treats a spouse who declines SSI as ineligible.
        # The shared calculation already handles deemed income and facilities.
        federal = person("ssi_federal_living_arrangement", period)
        single_claim = (
            declines
            & ~person("is_ssi_spousal_deeming_applies_monthly", period)
            & (federal != SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY)
        )
        if not np.any(single_claim):
            return payment

        # SI 01320.430 C.3–4 tests the claimant and the couple separately.
        # Apply exclusions once to each budget before comparing federal rates.
        year = period.this_year
        earned = person("ssi_earned_income", year).astype(np.float64) / MONTHS_IN_YEAR
        unearned = (
            person("ssi_unearned_income", year).astype(np.float64) / MONTHS_IN_YEAR
        )
        support = person("ssi_in_kind_support_and_maintenance_monthly", period)
        own = _apply_ssi_exclusions_monthly(
            earned, unearned + support, parameters, period
        )
        combined = _apply_ssi_exclusions_monthly(
            _ssi_couple_total(person, year, earned),
            _ssi_couple_total(person, year, unearned) + support,
            parameters,
            period,
        )
        ssi = parameters(period).gov.ssa.ssi.amount
        individual_rate = ssi_living_arrangement_amount(
            person, period, parameters, ssi.individual
        )
        couple_rate = ssi_living_arrangement_amount(
            person, period, parameters, ssi.couple
        )
        excess = max_(own - individual_rate, combined - couple_rate)
        supplement = max_(p.individual[arrangement] - max_(excess, 0), 0)
        # spouse_declines_ssi already requires the claimant to take up SSI.
        paid = person("is_ssi_eligible", period) * federal_supplement_payment(
            supplement, parameters, period
        )
        return where(single_claim, paid, payment)
