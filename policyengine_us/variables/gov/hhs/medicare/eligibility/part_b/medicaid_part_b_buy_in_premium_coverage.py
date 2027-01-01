from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.msp_participation import (
    ssi_brings_medicaid,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    other_medicaid_buy_in,
)


class medicaid_part_b_buy_in_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium paid by a state Medicaid buy-in"
    definition_period = YEAR
    defined_for = "medicare_part_b_enrolled"
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831#i_5",
        "https://www.law.cornell.edu/cfr/text/42/431.625#d",
        # PDF pages 17,20-21,37,60-62
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=17",
        "https://www.law.cornell.edu/uscode/text/42/1395v#d",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)(5)",
        "https://www.ecfr.gov/current/title-42/section-407.42#p-407.42(b)",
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
        "needy. In all-group states, annual coverage applies to optional "
        "senior or disabled Medicaid, medically needy eligibility without "
        "the standard premium, and the Pennsylvania supplement group. "
        "Anyone else there who is enrolled in Medicaid and within the "
        "Medicare Savings Program limits keeps the buy-in after declining "
        "that program. "
        "SSI alone still counts month by month. "
        "An annual enrollment input overrides take-up. Beside someone "
        "else's entry, a missing one leaves an SSI recipient's take-up in "
        "place. For anyone else it reads as false, so in all-group states "
        "a false entry preserves prior QI coverage unless take-up is also "
        "false. "
        "In the 23 narrower states we omit deemed SSI groups under 42 CFR "
        "407.42(b)(1)(ii), including 1619(b) and disabled adult children. "
        "The federal and state shares under 42 CFR 431.625(d) are outside "
        "this calculation. As with Medicare Savings Program "
        "coverage, any income-related monthly adjustment amount stays with "
        "the enrollee."
    )

    def formula(person, period, parameters):
        # The Section 1634 and SSI-criteria test of is_ssi_recipient_for_medicaid.
        state = person.household("state_code_str", period)
        ssi_medicaid_state = ssi_brings_medicaid(person, period, parameters)
        # 42 CFR 407.42(b)(3): where the agreement covers all Medicaid groups,
        # the buy-in follows Medicaid enrollment, so a person who declines the
        # Medicare Savings Program keeps it.
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        declines_msp = (
            all_groups
            & ~person("takes_up_msp_if_eligible", period)
            & person("is_federal_medicaid_immigration_status_eligible", period)
        )
        keeps_buy_in = declines_msp
        if declines_msp.any():
            # Medicaid can depend on the net premium, for example through the
            # SNAP medical deduction. Read enrollment in a private branch that
            # counts the premium before this buy-in, as Medicaid's tests do.
            simulation = person.simulation
            with temporary_override_branch(
                simulation,
                f"{simulation.branch_name}_part_b_buy_in_medicaid_{period}",
                period,
                {"medicaid_part_b_buy_in_premium_coverage": np.zeros(person.count)},
            ) as branch:
                branch_person = branch.populations["person"]
                keeps_buy_in = declines_msp & branch_person("medicaid_enrolled", period)
                # Medicaid cannot pay the very expense used to meet spenddown
                # (42 CFR 435.831(i)(5)). Keep independently established routes.
                if not has_input_for_period(simulation, "medicaid_enrolled", period):
                    category = branch_person("medicaid_category", period)
                    needs_spenddown = (
                        category == category.possible_values.MEDICALLY_NEEDY
                    )
                    keeps_buy_in = keeps_buy_in & (
                        ~needs_spenddown
                        | branch_person(
                            "meets_medically_needy_limits_without_part_b_premium",
                            period,
                        )
                    )
        # 42 USC 1395v(d)(2)(C) and (d)(3)(A): buy-in coverage runs month by
        # month while the person receives SSI.
        monthly_premium = person("base_part_b_premium", period) / MONTHS_IN_YEAR
        coverage = 0
        for month in period.get_subperiods(MONTH):
            receives_ssi = (person("ssi", month) > 0) | person("receives_ssi", month)
            within_msp_limits = person("msp_income_eligible", month) & person(
                "msp_asset_eligible", month
            )
            covered = (receives_ssi & ssi_medicaid_state) | (
                keeps_buy_in & within_msp_limits
            )
            coverage = coverage + where(covered, monthly_premium, 0)
        if not np.any(all_groups):
            return coverage
        enrolled, _ = other_medicaid_buy_in(person, period, all_groups)
        annual = where(enrolled, person("base_part_b_premium", period), 0)
        return max_(coverage, annual)
