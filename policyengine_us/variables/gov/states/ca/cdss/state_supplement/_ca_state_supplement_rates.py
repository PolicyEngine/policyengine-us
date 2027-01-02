from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    COMBINED_COVERAGE,
    supplement_ignores_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


def ca_in_title_xix_facility(person, period):
    """Whether a person lives in a Title XIX medical facility (MPP 49-050.26).

    Reads both the California input and SSI's living arrangement. The yearly
    input doesn't count for a child whose $30 rate in a private facility
    depends on private insurance (POMS SI SF01415.110 A).
    """
    arrangement = person("ssi_state_supplement_living_arrangement", period)
    return ~supplement_ignores_limit(person, period) & (
        person("ca_in_medical_care_facility", period.this_year)
        | (arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY)
    )


def ca_state_supplement_rates(person, period, parameters, joint):
    """Return a person's monthly state shares at the individual and couple rates.

    WIC 12200 sets one standard for each recipient or married couple, and the
    living arrangement selects it (MPP 49-050.2; POMS SI 01415.058 B):
    - Title XIX medical facility: the facility share alone (WIC 12200(h)).
    - Non-medical out-of-home care: one share for every category, including
      children (WIC 12200(g)).
    - Independent living: the highest category the person or couple qualifies
      for (POMS SI 01415.058 B.2 note). A blind child takes the blind share
      (WIC 12200(a)), and a disabled child under 18 the disabled minor share
      (WIC 12200(f)). The no-cooking allowance goes only with the aged or
      disabled share (WIC 12200(e)), not the blind or disabled minor shares.
    - Child on SSI's $30 rate because of private insurance: in a private
      facility the blind or disabled share without the no-cooking allowance
      (POMS SI SF01415.110 A, code A). In a public one no share: SI 00520.011
      F.4 needs a state rate for these children, and the facility share needs
      Medicaid to pay most of the cost (SI SF01415.170 A, code J).
    The couple rate is for the whole couple. In a joint computation the
    category counts cover the person and the spouse SSI's spouse test
    identifies, whatever their tax roles.
    Outside a joint computation the ineligible spouse takes the person's
    category (POMS SI 01320.430 C.7).
    NOTE: the household-of-another shares (POMS SI 01415.058 codes D, F and G)
    are not modeled (issue 7892), so those recipients keep these shares.
    NOTE: a child in a non-parent relative's home takes the out-of-home care
    share (POMS SI 01415.058 B.1 code B) only with in_out_of_home_care_facility.
    """
    p = parameters(period).gov.states.ca.cdss.state_supplement.payment_standard
    fbr = parameters(period).gov.ssa.ssi.amount
    age = person("age_in_month", period)
    private_insurance = person(COMBINED_COVERAGE, period)
    private_facility = supplement_ignores_limit(person, period)
    child = (
        person("is_tax_unit_dependent", period.this_year)
        & (age < p.dependent.age_limit)
        & ~private_facility
    )
    blind = person("is_blind", period.this_year)
    aged_or_disabled = (age >= p.aged_or_disabled.age_threshold) | person(
        "is_ssi_disabled", period.this_year
    )
    # NOTE: living_arrangements_allow_for_food_preparation defaults to true
    # and the microdata do not set it, so the no-cooking allowance (+$128.87
    # a month in 2026, +$257.74 for a couple) applies only when the input is
    # set to false (issue 10296).
    no_cooking = ~private_facility & ~person.household(
        "living_arrangements_allow_for_food_preparation", period.this_year
    )
    medical_facility = ca_in_title_xix_facility(person, period)
    # A month in a private medical facility isn't one in a nonmedical home.
    out_of_home_care = (
        person("in_out_of_home_care_facility", period.this_year) & ~private_facility
    )
    # POMS SI SF01415.120 B.4 excludes an SSI recipient living with an
    # ineligible spouse from code B. A CAPI recipient's spouse can qualify
    # for CAPI despite failing SSI's noncitizen test.
    if np.any(out_of_home_care):
        spouse = _ssi_spouse_index(person, period)
        safe_spouse = np.maximum(spouse, 0)
        eligible = person("is_ssi_eligible", period)
        ineligible_spouse_at_home = (
            (spouse >= 0) & ~eligible[safe_spouse] & ~medical_facility[safe_spouse]
        )
        out_of_home_care = out_of_home_care & ~(eligible & ineligible_spouse_at_home)

    community_individual = max_(
        blind * p.blind.single,
        aged_or_disabled
        * where(
            child,
            p.dependent.amount,
            p.aged_or_disabled.amount.single + no_cooking * p.allowance.food.single,
        ),
    )
    individual = select(
        [private_insurance & ~private_facility, medical_facility, out_of_home_care],
        [0, p.allowance.medical_care_facility, p.allowance.out_of_home_care],
        default=community_individual,
    )

    blind_count = where(
        joint, _ssi_couple_total(person, period.this_year, blind.astype(int)), 2 * blind
    )
    aged_or_disabled_count = where(
        joint,
        _ssi_couple_total(person, period.this_year, aged_or_disabled.astype(int)),
        2 * aged_or_disabled,
    )
    two_blind = (blind_count > 1) * p.blind.married.two_blind
    one_blind = (blind_count == 1) * p.blind.married.one_blind
    # NOTE: a couple with one aged or disabled member always has a blind
    # member, whose rate is higher, so only two count here. That couple gets no
    # allowance. POMS code C adds the individual allowance for it; PolicyEngine
    # follows the statute (ruled 2026-10-29, PR 10379 comment 6509402355).
    aged_or_disabled_couple = (aged_or_disabled_count > 1) * (
        p.aged_or_disabled.amount.married + no_cooking * p.allowance.food.married
    )
    community_couple = max_(max_(two_blind, one_blind), aged_or_disabled_couple)
    # The couple out-of-home care total is twice the individual total, so its
    # share moves with the federal rates (CDSS 2026 May Revision, page 26).
    out_of_home_care_couple = (
        2 * (fbr.individual + p.allowance.out_of_home_care) - fbr.couple
    )
    couple = select(
        [medical_facility, out_of_home_care],
        [p.allowance.medical_care_facility_couple, out_of_home_care_couple],
        default=community_couple,
    )
    return individual, couple
