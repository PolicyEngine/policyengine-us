from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


class medicaid_part_b_buy_in_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium paid by a state Medicaid buy-in for SSI recipients"
    definition_period = MONTH
    defined_for = "medicare_part_b_enrolled"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395v#d",
        "https://www.ecfr.gov/current/title-42/section-407.40#p-407.40(c)(5)",
        "https://www.ecfr.gov/current/title-42/section-407.42#p-407.42(b)(1)",
        "https://www.law.cornell.edu/uscode/text/42/1382h#b",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502302010",
        "https://www.ecfr.gov/current/title-42/section-408.28",
        "https://secure.ssa.gov/poms.nsf/lnx/0600815001",
    )
    documentation = (
        "Monthly standard Part B premium a state pays under its Part B buy-in "
        "agreement for an enrollee who has Medicaid as an SSI recipient, "
        "including months of protected section 1619(b) status. "
        "Medicare Savings Program coverage is msp_part_b_premium_coverage. "
        "SSI recipients in Section 1634 and SSI-criteria states are covered, "
        "and so are SSI recipients who qualify for Medicaid under a Section "
        "209(b) state's more restrictive criteria, since 42 CFR "
        "407.42(b)(1)(i) includes SSI recipients covered as categorically "
        "needy. For protected status in a 209(b) state, report whether "
        "the person qualified for Medicaid just before entering section 1619. "
        "Other full-benefit Medicaid groups, such as the medically "
        "needy, are not covered here: whether a state's buy-in agreement "
        "includes them varies by state. As with Medicare Savings Program "
        "coverage, any income-related monthly adjustment amount stays with "
        "the enrollee."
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
        covered_classification = (classified == classifications.SECTION_1634) | (
            classified == classifications.SSI_CRITERIA
        )
        # The Section 209(b) test reads Medicaid countable income and
        # medically needy expenses, which count the premium before this
        # buy-in (medicare_part_b_premium_before_buy_in), so there is no cycle.
        # It tests eligibility, with no take-up step.
        ssi_medicaid_state = (is_covered & covered_classification) | person(
            "is_209b_ssi_recipient_for_medicaid", period.this_year
        )
        # Read only the reported month. An isolated SSI report does not
        # establish receipt for subsequent months.
        receives_ssi = person("ssi", period) > 0
        reported = monthly_input(person, period, "receives_ssi")
        if reported is not None:
            receives_ssi = receives_ssi | reported
        protected = person("medicaid_ltss_has_section_1619b_ssi_status", period)
        # In a 209(b) state protection continues prior Medicaid eligibility.
        # The current cash SSI test cannot establish this earlier condition.
        protected_state = (is_covered & covered_classification) | (
            (classified == classifications.SECTION_209B)
            & person("medicaid_eligible_before_section_1619", period)
        )
        covered = (receives_ssi & ssi_medicaid_state) | (protected & protected_state)
        return where(covered, person("base_part_b_premium", period), 0)
