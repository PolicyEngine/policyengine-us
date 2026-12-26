from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)


class ok_ssp(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma State Supplemental Payment"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5",
        # The same rule as proposed in OKDHS circulation WF 22-15.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=12",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-4",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-2",
        "https://www.oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/eligibility-and-countable-income/countable-income-and-resources/determination-of-countable-income-for-individuals-categorically-.html",
    )
    documentation = (
        "When an ineligible spouse's needs are included in a TANF benefit, "
        "Oklahoma ignores that spouse's income and uses the individual standard."
    )
    defined_for = "ok_ssp_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ssp
        ssi = parameters(period).gov.ssa.ssi.amount
        # OAC 340:15-1-4(9)(B)(i): countable income must be less than 100
        # percent of the FBR plus the maximum SSP amount.
        individual_standard = ssi.individual + p.maximum_payment
        couple_standard = ssi.couple + 2 * p.maximum_payment
        eligible = person("ok_ssp_eligible", period)
        joint = _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
        # NOTE: OAC 340:15-1-2 defines an ineligible spouse as one who is not
        # aged, blind or disabled, and is silent on an aged, blind or disabled
        # spouse who is not eligible. 340:15-1-4(10) applies 317:35-5-42, whose
        # (k)(1) defines an ineligible spouse as one living in the household
        # who "is not eligible for Supplemental Security Income (SSI)", as SSI
        # deeming does. Any spouse living together who is not SSP-eligible is
        # therefore treated as an ineligible spouse. Essential spouses (in the
        # case before 1974) are not modeled separately.
        arrangement = person("ssi_federal_living_arrangement", period)
        in_facility = person("ssi_lives_in_medical_treatment_facility", period) | (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        apart = in_facility | person("is_incarcerated", period)
        spouse = _ssi_spouse_index(person, period.this_year)
        ineligible_spouse = (
            (spouse >= 0)
            & ~eligible[np.maximum(spouse, 0)]
            & ~apart[np.maximum(spouse, 0)]
        )
        # OAC 340:15-1-5(c)(4)(B)(ii): OKDHS "does not consider the spouse's
        # income" and uses the individual standard when the spouse is in TANF.
        # Under (c)(5)(B)(i), the spouse's and children's income counts for
        # TANF and none is deemed to the recipient. Calculated TANF depends
        # on SSP, so use reported inclusion.
        # Reported inclusion can change payments before 2026 as well.
        # Limitation: (c)(5)(B)(ii) and OAC 317:35-5-42(l)(3) exclude income
        # used for a child-only grant. We lack that amount, so this report
        # keeps the child allocation and counts the spouse's income as usual.
        in_tanf = person("ok_ssp_included_in_tanf_benefit", period.this_year)
        spouse_in_tanf = ineligible_spouse & in_tanf[np.maximum(spouse, 0)]
        ineligible_spouse = ineligible_spouse & ~spouse_in_tanf
        own = person("ok_ssp_own_countable_income", period)
        # Under (c)(4)(B)(ii), count only the claimant's individual SSI.
        # A couple share can exceed it. Use federal earnings here because
        # Oklahoma counts pretax premiums that SSI excludes (SI 00820.102C.2).
        earned = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
            0,
        )
        unearned = (
            person("ssi_unearned_income", period)
            + person(
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
            )
            + person("ssi_in_kind_support_and_maintenance_monthly", period)
        )
        federal_income = _apply_ssi_exclusions_monthly(
            earned, unearned, parameters, period
        )
        individual_ssi = max_(ssi.individual - federal_income, 0)
        paid_ssi = person("ssi", period)
        own = where(
            spouse_in_tanf,
            own - paid_ssi + min_(paid_ssi, individual_ssi),
            own,
        )
        combined = person("ok_ssp_countable_income", period)
        standard = where(
            joint,
            couple_standard,
            where(ineligible_spouse, p.ineligible_spouse_standard, individual_standard),
        )
        income = where(joint | ineligible_spouse, combined, own)
        gap = max_(standard - income, 0)
        # OAC 340:15-1-5(c)(1)(B) and Appendix C-1 Schedule VIII.A give one
        # spouse the odd dollar without naming which, so person-level amounts
        # follow member order while the couple total does not.
        first_share = np.floor(gap / 2)
        position = person.marital_unit.reference_entity.members_position
        first = position < position[np.maximum(spouse, 0)]
        payment = where(joint, where(first, first_share, gap - first_share), gap)
        # NOTE: 340:15-1-5(c)(6) tests a blind or disabled minor's income plus
        # deemed parental income against the SSP standard for an individual,
        # while 340:15-1-4(9)(B)(iii) and Appendix C-1 Schedule VIII.C say it
        # must be less than the FBR. The model follows the (c)(6) procedure.
        own_test = joint | (own < individual_standard)
        return own_test * min_(payment, p.maximum_payment)
