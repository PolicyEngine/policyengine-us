from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.basic_health_program.is_basic_health_program_eligible import (
    eligible_for_bhp_except_medicaid,
)
from policyengine_us.variables.gov.hhs.chip.is_chip_eligible_child import (
    eligible_for_child_chip_except_medicaid,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.meets_medicaid_medically_needy_limits import (
    meets_limits,
)


def medicaid_requires_spend_down(person, period, parameters):
    # The model's state income and resource limits are dated from 2018.
    # Earlier years keep their previous treatment.
    if period.start.year < 2018:
        return False
    eligible = person("is_medicaid_eligible", period)
    if not eligible.any():
        return eligible
    category = person("medicaid_category", period)
    needy = eligible & (category == category.possible_values.MEDICALLY_NEEDY)
    if not needy.any():
        return needy

    # The medically needy pathway excludes other covered categories except
    # transitional Medicaid. Check that and the routes outside that list.
    other_coverage = any_(
        person,
        period,
        [
            "is_transitional_for_medicaid",
            "ms_hmw_eligible",
            "ca_ffyp_eligible",
            "il_hbi_eligible",
            "ri_medicaid_state_funded_postpartum_eligible",
        ],
    )
    # CMS SHO 14-002, p. 7: medically needy coverage without a required
    # spend-down can be minimum essential coverage. Compare the same
    # annual household budget with and without deductible expenses.
    expenses = person("medicaid_medically_needy_medical_expenses", period)
    # 42 CFR 600.305(a)(3)(i) disregards non-MEC Medicaid for BHP.
    # Keep the ordinary coverage test, including any Exchange finding,
    # for these adults and children otherwise eligible for CHIP.
    return (
        needy
        & person("is_medically_needy_for_medicaid", period)
        & ~other_coverage
        & ~eligible_for_bhp_except_medicaid(person, period, parameters)
        & ~eligible_for_child_chip_except_medicaid(
            person, period, parameters, ignore_inferred_enrollment=True
        )
        & meets_limits(person, period, parameters, expenses)
        & ~meets_limits(person, period, parameters, np.zeros_like(expenses))
    )


def in_medicaid_coverage_gap(person, period, parameters):
    """Whether the person's tax unit is in the Medicaid coverage gap, where the
    model assumes that nobody buys a plan at full price."""
    # The gap: under the premium tax credit's income
    # floor, income-ineligible under the eligibility scale itself, with no
    # Medicaid pathway (required by the caller's own coverage test: a
    # non-expansion state, a status bar, or an Exchange's determination
    # under 26 CFR 1.36B-2(c)(2)(v)), and without either
    # below-poverty exception: for lawfully present immigrants (26 CFR
    # 1.36B-2(b)(5)), which 26 U.S.C. 36B(c)(1)(B) carried until P.L.
    # 119-21 repealed it from 2026, or for advance credit payments made on
    # an Exchange estimate of 100 to 400 percent of the poverty line (26
    # CFR 1.36B-2(b)(6)). The scale's own result is read, not just its
    # threshold, so a reform that makes the first bracket income-eligible
    # reopens the credit here instead of being blocked by a threshold that
    # did not move. The model assumes nobody in that gap buys the
    # full-price benchmark plan; charging it made a Wyoming adult at $0 of
    # income pay $11,769 a year (policyengine-us #9472). Only the floor is
    # gated: above the eligibility ceiling, where the 2026 subsidy cliff
    # returns, full price is what an enrollee pays.
    income_eligibility = parameters(period).gov.aca.ptc_income_eligibility
    magi_frac = person.tax_unit("aca_magi_fraction", period)
    floor = income_eligibility.thresholds[1]
    return (
        (magi_frac < floor)
        & ~income_eligibility.calc(magi_frac)
        & ~person.tax_unit("aca_ptc_below_fpl_exception", period)
    )


class is_aca_marketplace_enrollee(Variable):
    value_type = bool
    entity = Person
    label = "Person is enrolled in Marketplace coverage"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/45/155.305#a",
        "https://www.ecfr.gov/current/title-26/section-1.5000A-2#p-1.5000A-2(b)(2)(v)",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho-14-002.pdf#page=7",
        "https://uscode.house.gov/us/usc/t26/s36B/#c-1",
        # The credit's plans are those enrolled in through an Exchange
        # established by a State (36B(c)(2)(A)); "State" means the 50 States
        # and the District of Columbia (42 U.S.C. 18024(d)).
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2-A",
        "https://uscode.house.gov/us/usc/t42/s18024/#d",
        # An Exchange's finding at enrollment that a person is not eligible
        # for Medicaid, CHIP or a similar program holds for the credit.
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(2)(v)",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
    documentation = (
        "Whether a person meets the model's Marketplace enrollment conditions. "
        "These include the TIN, immigration-status, other-minimum-essential-"
        "coverage and Medicaid coverage-gap conditions of pays_aca_premium, "
        "without its premium condition, outside Puerto Rico, Guam and the "
        "Virgin Islands, which have no Exchange. A supplied pays_aca_premium "
        "of true still marks an enrollee there, as it does for every other "
        "condition. The credit stays 0 because the territories' infinite "
        "income fraction fails the income test. A child beyond the three "
        "oldest counts as an enrollee without an age-rated premium "
        "(45 CFR 147.102(c)(1)). pays_aca_premium is this "
        "variable restricted to those who pay one. So a supplied "
        "pays_aca_premium of true also marks an enrollee. This flag applies "
        "regardless of Marketplace take-up. The tax unit's modeled enrollment "
        "(enrolls_in_aca_marketplace) applies take-up and gates the calculated "
        "selected-plan premium used by used_aca_ptc. A person whose "
        "aca_advance_ptc_paid_on_eligible_estimate is true is treated as not "
        "eligible for the coverage in gov.aca.exchange_determination_coverage "
        "(Medicaid, CHIP and a Basic Health Program), at any household "
        "income: an Exchange authorizes advance payments only after finding "
        "the person not eligible for other minimum essential coverage (45 CFR "
        "155.305(f)(1)(ii)(B)), and 26 CFR 1.36B-2(c)(2)(v) keeps that "
        "finding for the coverage period. The finding is the person's own, so "
        "a family member whose coverage got no advance payments keeps these "
        "bars. Reported Medicaid or CHIP coverage, including a supplied "
        "has_qualifying_non_marketplace_health_coverage_at_interview, still "
        "bars the credit. The model is annual, so the finding holds for the "
        "whole year. Eligibility for a working disabled Medicaid Buy-In in "
        "only some months does not bar enrollment in the other months. If "
        "another enrollee on the return does not share those months, January's "
        "Buy-In eligibility decides for the whole year."
    )

    def formula(person, period, parameters):
        if has_input_for_period(person.simulation, "pays_aca_premium", period):
            supplied_pays = person("pays_aca_premium", period)
            if period.start.year == 2014 or supplied_pays.all():
                return supplied_pays
        immigration_eligible = person("is_aca_ptc_immigration_status_eligible", period)
        taxpayer_has_tin = person.tax_unit("taxpayer_has_tin", period)
        is_status_eligible = taxpayer_has_tin & immigration_eligible

        p = parameters(period).gov.aca
        has_barring_coverage = add(person, period, p.ineligible_coverage) > 0
        # 26 CFR 1.36B-2(c)(2)(v): "An individual is treated as not eligible
        # for Medicaid, CHIP, or a similar program such as a Basic Health
        # Program, for a period of coverage under a qualified health plan if,
        # when the individual enrolls in the qualified health plan, an
        # Exchange conducts an eligibility determination ... and determines
        # or assesses the individual to be not eligible for coverage under the
        # program." Before 2025 the first sentence reads "or a similar
        # program" and "determines or considers ... the individual to be not
        # eligible for Medicaid or CHIP" (1.36B-2(e)(6)). An Exchange
        # authorizes advance payments only for an applicant who "is not
        # eligible for minimum essential coverage" (45 CFR
        # 155.305(f)(1)(ii)(B)), so advance payments on an eligible estimate
        # for a person's coverage carry that finding for the person, at any
        # household income (Example 5 of 1.36B-2(c)(2)(vi): 130 percent of
        # the poverty line). The finding is the individual's own: an Exchange
        # authorizes advance payments when "one or more applicants" in the
        # family qualify (45 CFR 155.305(f)(1)(ii)), so the input is read for
        # each person. The rule's exception for intentional or reckless
        # incorrect information (from 2017, 1.36B-2(e)(2)) is applied by
        # leaving the input false.
        exchange_determined = person(
            "aca_advance_ptc_paid_on_eligible_estimate", period
        )
        # The interview coverage flag sums its own list, which counts CHIP
        # eligibility, so unless the flag is supplied its sources are summed
        # here directly, without the determined ones. A supplied flag is
        # reported coverage and still bars the credit, as does reported
        # Medicaid or CHIP coverage in the flag's list.
        sources = list(p.ineligible_coverage)
        interview_flag = "has_qualifying_non_marketplace_health_coverage_at_interview"
        if interview_flag in sources and not has_input_for_period(
            person.simulation, interview_flag, period
        ):
            sources.remove(interview_flag)
            sources = sources + list(p.qualifying_non_marketplace_health_coverage)
        undetermined_coverage = [
            source
            for source in sources
            if source not in p.exchange_determination_coverage
        ]
        has_undetermined_coverage = add(person, period, undetermined_coverage) > 0
        is_coverage_eligible = ~where(
            exchange_determined, has_undetermined_coverage, has_barring_coverage
        )

        # 26 CFR 1.5000A-2(b)(2)(v) excepts "Coverage for medically needy
        # individuals". Whether NY's other state-funded DACA group bars
        # the credit is unresolved. Preserve the credit for both groups
        # while still counting independently reported coverage.
        ny_non_magi = person("ny_non_magi_daca_medicaid_eligible", period)
        # A Buy-In, or section 1619 status, that leaves months of the year free
        # bars the credit only then (26 U.S.C. 36B(b)(1) and (c)(2)(B)(i)), which
        # marketplace_share_of_year_outside_family_medicaid takes off.
        buy_in_fraction = person("medicaid_part_year_buy_in_fraction", period)
        part_year_buy_in = buy_in_fraction > 0
        exempt_medicaid = (
            ny_non_magi
            | medicaid_requires_spend_down(person, period, parameters)
            | part_year_buy_in
        )
        if exempt_medicaid.any():
            inferred = ["is_medicaid_eligible"]
            if not has_input_for_period(person.simulation, "medicaid_enrolled", period):
                inferred.append("medicaid_enrolled")
            other_sources = [source for source in sources if source not in inferred]
            other_undetermined = [
                source
                for source in other_sources
                if source not in p.exchange_determination_coverage
            ]
            is_coverage_eligible = where(
                exempt_medicaid,
                ~where(
                    exchange_determined,
                    add(person, period, other_undetermined) > 0,
                    add(person, period, other_sources) > 0,
                ),
                is_coverage_eligible,
            )

        in_coverage_gap = in_medicaid_coverage_gap(person, period, parameters)

        # Puerto Rico, Guam and the Virgin Islands have no Exchange: 36B(c)(2)(A)
        # counts plans enrolled in through an Exchange established by a State,
        # and 42 U.S.C. 18024(d) defines a State as the 50 States and the
        # District of Columbia. So nobody in them enrolls in a Marketplace
        # plan.
        state_group = person.household("state_group", period)
        groups = state_group.possible_values
        has_exchange = (
            (state_group != groups.GU)
            & (state_group != groups.PR)
            & (state_group != groups.VI)
        )

        enrolled = (
            is_status_eligible & is_coverage_eligible & ~in_coverage_gap & has_exchange
        )
        if part_year_buy_in.any():
            # Enrollees with different months share one yearly credit, so no
            # month can come off it. January's Buy-In status then decides for
            # the worker's whole year.
            longest = person.tax_unit.max(where(enrolled, buy_in_fraction, 0))
            shortest = person.tax_unit.min(where(enrolled, buy_in_fraction, 1))
            barred_by_january = part_year_buy_in & person(
                "is_working_disabled_buy_in_for_medicaid_monthly", period.first_month
            )
            enrolled = enrolled & ~((shortest != longest) & barred_by_january)
        # Everyone who pays an age-rated premium is an enrollee, so a supplied
        # pays_aca_premium of true marks one. The formula of pays_aca_premium
        # reads this variable, so only a supplied value is read.
        if has_input_for_period(person.simulation, "pays_aca_premium", period):
            enrolled = enrolled | person("pays_aca_premium", period)
        return enrolled
