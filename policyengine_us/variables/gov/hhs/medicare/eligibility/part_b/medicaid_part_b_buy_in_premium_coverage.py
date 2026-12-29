from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_209b_ssi_recipient_for_medicaid import (
    meets_209b_medicaid_criteria,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_engaged_in_sga import (
    earnings_exceed_ssi_sga,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    other_medicaid_buy_in,
)


class medicaid_part_b_buy_in_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium paid by a state Medicaid buy-in"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/407.42#b",
        "https://www.law.cornell.edu/cfr/text/42/431.625#d",
        # PDF pages 20-22,37,60-62
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=20",
        "https://www.law.cornell.edu/uscode/text/42/1395v#d",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)",
        "https://www.law.cornell.edu/uscode/text/42/1382h#b",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010#d",
        "https://secure.ssa.gov/poms.NSF/lnx/0502302015",
        "https://www.ecfr.gov/current/title-42/section-435.121#p-435.121(b)",
        "https://www.ecfr.gov/current/title-42/section-408.28",
        "https://secure.ssa.gov/poms.nsf/lnx/0600815001",
    )
    documentation = (
        "Monthly standard Part B premium a state pays under its Part B buy-in "
        "agreement, including enrollment of Part A-only beneficiaries. "
        "Medicare Savings Program coverage is msp_part_b_premium_coverage. "
        "SSI recipients in Section 1634 states are covered automatically. "
        "In SSI-criteria states coverage requires a Medicaid application, "
        "and SSI recipients must also meet the requirements of a Section "
        "209(b) state if applicable, since 42 CFR "
        "407.42(b)(1)(i) includes SSI recipients covered as categorically "
        "needy. A month of section 1619(b) status counts as SSI receipt for "
        "Medicaid (42 U.S.C. 1382h(b)(1)), so 42 CFR 407.42(b)(1)(ii) places "
        "it in the same group. In a 209(b) state, a section 1619(a) or (b) "
        "individual also stays covered when reported eligible for Medicaid "
        "in the month before first qualifying under section 1619 (42 U.S.C. "
        "1382h(b)(3)). In all-group states, coverage also applies to optional "
        "senior or disabled Medicaid, medically needy eligibility without "
        "the standard premium, and the Pennsylvania supplement group. "
        "Unmodeled deemed groups include disabled adult children. "
        "Any income-related adjustment remains with the enrollee."
    )

    def formula(person, period, parameters):
        # The Section 1634 and SSI-criteria test of is_ssi_recipient_for_medicaid.
        state = person.household("state_code_str", period.this_year)
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        is_covered = categories.ssi_recipient.is_covered[state].astype(bool)
        classified = person(
            "medicaid_ssi_recipient_state_classification", period.this_year
        )
        classifications = classified.possible_values
        applies = person("takes_up_medicaid_if_eligible", period.this_year)
        if has_input_for_period(
            person.simulation, "medicaid_enrolled", period.this_year
        ):
            applies = person("medicaid_enrolled", period.this_year)
        covered_classification = (classified == classifications.SECTION_1634) | (
            (classified == classifications.SSI_CRITERIA) & applies
        )
        # The Section 209(b) test reads Medicaid countable income and
        # medically needy expenses, which count the premium before this
        # buy-in (medicare_part_b_premium_before_buy_in), so there is no cycle.
        year = period.this_year
        ssi_medicaid_state = is_covered & covered_classification
        if np.any(classified == classifications.SECTION_209B):
            # Apply the extra state criteria to this month's SSI receipt.
            if has_input_for_period(
                person.simulation, "is_209b_ssi_recipient_for_medicaid", year
            ):
                eligible = person("is_209b_ssi_recipient_for_medicaid", year)
            else:
                eligible = meets_209b_medicaid_criteria(person, year, parameters)
            ssi_medicaid_state = ssi_medicaid_state | (applies & eligible)
        # 42 USC 1395v(d)(2)(C) and (d)(3)(A): buy-in coverage runs month by
        # month while the person receives SSI.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # 42 USC 1382h(b)(1) treats a section 1619(b) month as SSI receipt for
        # Medicaid, which 42 CFR 407.42(b)(1)(ii) places in buy-in group 1.
        section_1619b = person("medicaid_ltss_has_section_1619b_ssi_status", period)
        # Continuing disability-based status can persist past age 65.
        section_1619a = (
            receives_ssi
            & person("meets_ssi_disability_criteria", year)
            & person("ssi_section_1619a_continuing_recipient", year)
            & earnings_exceed_ssi_sga(person, year, parameters)
        )
        # 42 USC 1382h(b)(3): in a 209(b) state, a section 1619(a) or (b)
        # individual stays on Medicaid if eligible for it in the month before
        # first qualifying under section 1619.
        protected_state = (is_covered & covered_classification) | (
            (classified == classifications.SECTION_209B)
            & applies
            & person("was_medicaid_eligible_before_section_1619", period)
        )
        protected = (section_1619a | section_1619b) & protected_state
        covered = (receives_ssi & ssi_medicaid_state) | protected
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        if np.any(all_groups):
            other, _ = other_medicaid_buy_in(person, period.this_year, all_groups)
            covered = covered | other
        # 42 CFR 407.40(c)(1) requires the state to enroll the buy-in group.
        enrolled = person("medicare_enrolled", period.this_year) | person(
            "medicare_part_b_enrolled", period.this_year
        )
        return where(covered & enrolled, person("base_part_b_premium", period), 0)
