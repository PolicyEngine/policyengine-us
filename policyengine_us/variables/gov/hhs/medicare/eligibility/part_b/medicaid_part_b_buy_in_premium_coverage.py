from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    eligible as worker_eligible,
)


class medicaid_part_b_buy_in_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium paid by a state Medicaid buy-in"
    definition_period = YEAR
    defined_for = "medicare_part_b_enrolled"
    reference = (
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=37",
        "https://www.law.cornell.edu/uscode/text/42/1395v#d",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)(5)",
        "https://www.ecfr.gov/current/title-42/section-407.42#p-407.42(b)(1)(i)",
        "https://www.ecfr.gov/current/title-42/section-408.28",
        "https://secure.ssa.gov/poms.nsf/lnx/0600815001",
    )
    documentation = (
        "Annual standard Part B premium a state pays under its Part B buy-in "
        "agreement for an enrollee who has Medicaid as an SSI recipient, "
        "counted month by month in the months the person receives SSI. "
        "Medicare Savings Program coverage is msp_part_b_premium_coverage. "
        "SSI recipients in Section 1634 and SSI-criteria states are covered, "
        "and so are SSI recipients who qualify for Medicaid under a Section "
        "209(b) state's more restrictive criteria, since 42 CFR "
        "407.42(b)(1)(i) includes SSI recipients covered as categorically "
        "needy. The shared state-plan working disabled groups are included "
        "for months purchased with premium-free Part A in all-group states. "
        "Other full-benefit Medicaid groups, such as the medically "
        "needy, are not covered here: whether a state's buy-in agreement "
        "includes them varies by state. As with Medicare Savings Program "
        "coverage, any income-related monthly adjustment amount stays with "
        "the enrollee."
    )

    def formula(person, period, parameters):
        # The Section 1634 and SSI-criteria test of is_ssi_recipient_for_medicaid.
        state = person.household("state_code_str", period)
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        is_covered = categories.ssi_recipient.is_covered[state].astype(bool)
        classified = person("medicaid_ssi_recipient_state_classification", period)
        classifications = classified.possible_values
        covered_classification = (classified == classifications.SECTION_1634) | (
            classified == classifications.SSI_CRITERIA
        )
        # The Section 209(b) test reads Medicaid countable income and
        # medically needy expenses, which count the premium before this
        # buy-in (medicare_part_b_premium_before_buy_in), so there is no cycle.
        # It tests eligibility, with no take-up step.
        ssi_medicaid_state = (is_covered & covered_classification) | person(
            "is_209b_ssi_recipient_for_medicaid", period
        )
        # 42 USC 1395v(d)(2)(C) and (d)(3)(A): buy-in coverage runs month by
        # month while the person receives SSI.
        monthly_premium = person("base_part_b_premium", period) / MONTHS_IN_YEAR
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        workers = buy_in.covers_all_medicaid_groups[state].astype(bool)
        if workers.any():
            enrollment = (
                "medicaid_enrolled"
                if has_input_for_period(person.simulation, "medicaid_enrolled", period)
                else "takes_up_medicaid_if_eligible"
            )
            workers = (
                workers
                & person("is_premium_free_part_a", period)
                & person(enrollment, period)
            )
        coverage = 0
        for month in period.get_subperiods(MONTH):
            receives_ssi = (person("ssi", month) > 0) | person("receives_ssi", month)
            covered = receives_ssi & ssi_medicaid_state
            # Avoid the national category calculation. Other programs can
            # depend on the net Part B premium. Count overlapping SSI once.
            if workers.any():
                participating = (
                    workers
                    & person("medicaid_worker_buy_in_state_plan_coverage", month)
                    & person("takes_up_medicaid_buy_in", month)
                )
                if has_input_for_period(
                    person.simulation, "medicaid_category_monthly", month
                ):
                    group = person("medicaid_category_monthly", month)
                    participating &= (
                        group == group.possible_values.WORKING_DISABLED_BUY_IN
                    )
                if participating.any():
                    if has_input_for_period(
                        person.simulation, "medicaid_worker_buy_in_eligible", month
                    ):
                        eligible_worker = person(
                            "medicaid_worker_buy_in_eligible", month
                        )
                    else:
                        eligible_worker = worker_eligible(
                            person, month, parameters, candidates=participating
                        )
                    covered |= participating & eligible_worker
            coverage += where(covered, monthly_premium, 0)
        return coverage
