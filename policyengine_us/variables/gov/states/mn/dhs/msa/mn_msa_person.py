from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dhs.msa.income.mn_msa_gross_income import (
    msa_wage_adjustment,
)
from policyengine_us.variables.gov.states.mn.dhs.msa.mn_msa_living_arrangement import (
    effective_arrangement,
    is_unsettled_couple,
    msa_couple_total,
    receives_ssi_during_stay,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)


class mn_msa_person(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid per-person amount"
    unit = USD
    definition_period = MONTH
    defined_for = "mn_msa_eligible_person"
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.435",
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.house.mn.gov/hrd/pubs/pap_MSA.pdf#page=2",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-072688.pdf#page=666",
    )

    def formula(person, period, parameters):
        # Countable-income logic intentionally duplicates
        # mn_msa_net_income_eligible to avoid a defined_for cycle (this
        # variable is gated on mn_msa_eligible_person, which depends on
        # mn_msa_net_income_eligible). Keep the two formulas in sync when
        # changing income treatment.
        # MSA inherits federal SSI's $20 / $65 / 1/2 disregards (CM 0018.18).
        # Section 256D.435 Subd. 4a also adopts SSI income exclusions;
        # ssi_earned_income already excludes salary-reduction premiums.
        # The SSI track substitutes the federal SSI FBR for the recipient's
        # post-disregard SSI payment so MSA tops up against the FBR rather
        # than the federal payment. CM 0022.12.01: "Do not make any adjustments
        # due to other income the client may have (SSA has already adjusted the
        # SSI payment)." FLA-D recipients are exempt from the $20
        # general disregard. Couples are computed using only the two spouses then
        # split 50/50 to avoid wasting disregards on asymmetric income.
        arrangement = person("mn_msa_payment_category", period)
        LA = arrangement.possible_values
        is_couple = LA.is_couple(arrangement)
        is_medicaid_facility = arrangement == LA.MEDICAID_FACILITY
        standard = person("mn_msa_assistance_standard", period)
        special_needs = person("mn_msa_special_needs_total", period)
        need_standard = standard + special_needs
        # Couple income is tested at the assistance-unit level, but modeled
        # special needs remain attached to the spouse with the allowance.
        couple_special_needs = msa_couple_total(person, period.this_year, special_needs)
        special_needs_share = special_needs / max_(couple_special_needs, 1)
        ssi = person("ssi", period)
        receives_ssi = ssi > 0
        # Somebody with an ineligible spouse is on the individual FBR (Combined
        # Manual 0020.21 and 0029.06.03). SSI can hold the couple rate during
        # deeming or half that rate for a spouse without qualifying status.
        # While the arrangement is unsettled, that rate and the recipient's other
        # income still count, so that the aid stays as it was (unsettled_amounts).
        unsettled = effective_arrangement(person, period) == LA.UNSETTLED
        # Beside a spouse in care it is always the rate for one person (20 CFR
        # 416.414(b)(3)).
        spouse_in_care = (
            msa_couple_total(person, period.this_year, is_medicaid_facility)
            > is_medicaid_facility
        )
        ssi_fbr = where(
            (~unsettled | spouse_in_care)
            & (~is_couple | person("is_ssi_spousal_deeming_applies_monthly", period)),
            ssi_living_arrangement_amount(
                person,
                period,
                parameters,
                parameters(period).gov.ssa.ssi.amount.individual,
            ),
            person("ssi_amount_if_eligible", period),
        )
        p = parameters(period).gov.ssa.ssi.income.exclusions
        # Net income uses SSI's income exclusions (Minn. Stat. 256D.435 subd.
        # 4a), so interest and dividends stay out, as in
        # mn_msa_net_income_eligible.
        # Candidate: us-mn:msa-interest-and-dividends until registered.
        raw_unearned = add(
            person,
            period,
            [
                "ssi_unearned_income",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly",
            ],
        )
        disregard = where(is_medicaid_facility, 0, p.general)

        # In the year of a stay, spouses at home together are one couple (256D.44
        # subd. 3(b)). If it is open whether they are a separate household, the
        # aid of each stays as it was, up to half of what a couple alone gets.
        unsettled_couple = is_unsettled_couple(person, period)
        standards = parameters(period).gov.states.mn.dhs.msa.assistance_standard
        couple_standard = where(
            unsettled_couple, standards.amount.COUPLE_LIVING_ALONE, standard
        )
        # § 256D.435 subds. 1 and 5. The FBR, less the disregard, replaces an
        # SSI recipient's own other income. When only one spouse gets SSI, the
        # other spouse's unearned income still counts.
        spouse_unearned = where(receives_ssi, 0, raw_unearned)
        couple_ssi_countable = max_(
            msa_couple_total(person, period.this_year, ssi_fbr + spouse_unearned)
            - disregard,
            0,
        )
        couple_ssi_supplement = (
            max_(couple_standard - couple_ssi_countable, 0) / 2
            + max_(
                couple_special_needs - max_(couple_ssi_countable - couple_standard, 0),
                0,
            )
            * special_needs_share
        )
        # CM 0020.21 and 20 CFR 416.414: Minnesota can recognize a
        # facility stay even when federal SSI still uses a community rate.
        federal = person("ssi_federal_living_arrangement", period)
        state_only_facility = (
            is_medicaid_facility
            & ~unsettled
            & (federal != federal.possible_values.MEDICAL_TREATMENT_FACILITY)
        )
        facility_rate = parameters(period).gov.ssa.ssi.amount.medical_facility
        ssi_fbr = where(state_only_facility, facility_rate, ssi_fbr)
        individual_ssi_countable = max_(
            ssi_fbr + where(unsettled, raw_unearned, 0) - disregard, 0
        )
        individual_ssi_supplement = max_(need_standard - individual_ssi_countable, 0)
        ssi_track = where(is_couple, couple_ssi_supplement, individual_ssi_supplement)

        # Non-SSI track: applies federal SSI exclusions ($20 + $65 + 1/2)
        # to raw earned and unearned income. Helper accepts annual amounts
        # and returns annual countable; convert to monthly to match MSA.
        annual_earned = add(
            person,
            period.this_year,
            [
                "ssi_earned_income_after_spousal_loss",
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            ],
        )
        adjustment = msa_wage_adjustment(person, period)
        annual_earned = annual_earned + adjustment
        annual_unearned = add(
            person,
            period.this_year,
            [
                "ssi_unearned_income",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly",
            ],
        )
        # SSI pays homeless spouses as individuals (POMS SI 00835.060 B.7), so one
        # can get it without the other. The FBR replaces the income of whoever
        # does (256D.435 subd. 1). The couple's total takes one $20 disregard.
        homeless_couple = is_couple & person.household("is_homeless", period.this_year)
        own_fbr = homeless_couple & receives_ssi
        # SSI keeps one homeless spouse's business loss from the other's earnings.
        # The couple's total here takes it off.
        loss = min_(person("ssi_earned_income", period.this_year), 0)
        annual_earned = annual_earned + where(homeless_couple, loss, 0)
        annual_earned = where(own_fbr, 0, annual_earned)
        annual_unearned = where(own_fbr, ssi_fbr * MONTHS_IN_YEAR, annual_unearned)
        couple_earned = msa_couple_total(person, period.this_year, annual_earned)
        couple_unearned = msa_couple_total(person, period.this_year, annual_unearned)
        couple_non_ssi_countable_annual = _apply_ssi_exclusions(
            couple_earned, couple_unearned, parameters, period
        )
        individual_non_ssi_countable_annual = _apply_ssi_exclusions(
            annual_earned, annual_unearned, parameters, period
        )
        couple_non_ssi_countable = couple_non_ssi_countable_annual / MONTHS_IN_YEAR
        individual_non_ssi_countable = (
            individual_non_ssi_countable_annual / MONTHS_IN_YEAR
        )
        # A spouse's or parent's income isn't deemed to somebody who has left
        # the household for more than a temporary absence (20 CFR 416.1167(a)).
        facility_countable = (
            _apply_ssi_exclusions(
                person("ssi_earned_income", period.this_year) + adjustment,
                person("ssi_unearned_income", period.this_year),
                parameters,
                period,
            )
            / MONTHS_IN_YEAR
        )
        # Nor does either spouse's business loss lower the other's pay.
        own_income_only = (
            msa_couple_total(person, period.this_year, state_only_facility) > 0
        )
        individual_non_ssi_countable = where(
            own_income_only, facility_countable, individual_non_ssi_countable
        )
        couple_non_ssi_supplement = (
            max_(couple_standard - couple_non_ssi_countable, 0) / 2
            + max_(
                couple_special_needs
                - max_(couple_non_ssi_countable - couple_standard, 0),
                0,
            )
            * special_needs_share
        )
        individual_non_ssi_supplement = max_(
            need_standard - individual_non_ssi_countable, 0
        )
        non_ssi_track = where(
            is_couple, couple_non_ssi_supplement, individual_non_ssi_supplement
        )

        # At the facility rate, own income exhausts facility SSI.
        use_ssi = (
            receives_ssi_during_stay(
                person, period, state_only_facility, facility_countable, ssi_fbr
            )
            & ~homeless_couple
            & (~state_only_facility | (individual_non_ssi_countable < facility_rate))
        )
        amount = where(use_ssi, ssi_track, non_ssi_track)
        couple_amount = where(use_ssi, couple_ssi_supplement, couple_non_ssi_supplement)
        return where(unsettled_couple, min_(amount, couple_amount), amount)
