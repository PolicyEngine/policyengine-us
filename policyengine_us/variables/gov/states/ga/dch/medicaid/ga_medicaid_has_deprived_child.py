from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent.is_medicaid_caretaker_of_dependent_child import (
    cares_for_medicaid_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ga_medicaid_has_deprived_child(Variable):
    value_type = bool
    entity = Person
    label = "Georgia Medicaid caretaker has a child deprived of parental support"
    documentation = (
        "Whether a caretaker has a child deprived of parental support for Georgia's "
        "parent and caretaker relative group, through a parent's absence, "
        "incapacity or unemployment. When the child's parent ids name two "
        "parents in the home, the rule looks at those two, whichever returns "
        "they file. Otherwise the tax filers, and a filer's spouse at home who "
        "files separately, stand for the child's parents, even when one is a "
        "stepparent or both are other relatives, such as grandparents. If "
        "unmarried parents live together, name both in the child's parent ids, "
        "or the child counts as having an absent parent. The "
        "parent with the higher earnings this year stands for the principal "
        "earner, whom the rule identifies from the 24 months before the "
        "application. A parent with no hours reported counts as working none. "
        "The caretaker rule applies to these children, including when a "
        "parent reports primary care for a child on another return."
    )
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/GA/GA-13-0020-MM1.pdf#page=17",
        # Applies the July 1996 text of sections 606 and 607(a).
        "https://www.law.cornell.edu/uscode/text/42/1396u-1#b_1_A",
        # Section 607(a) tests "the parent who is the principal earner".
        "https://www.govinfo.gov/content/pkg/USCODE-1994-title42/pdf/USCODE-1994-title42-chap6-subchapIV_2-partA-sec607.pdf#page=1",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/cfr/text/45/233.90#c_1_iv",
        # Defines the principal earner. The section left the CFR on
        # September 29, 2026, so this links the version before that.
        "https://www.ecfr.gov/on/2026-07-30/title-45/section-233.100#p-233.100(a)(3)(vi)(A)",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        # 45 CFR 233.90(c)(1)(iv) accepts a Social Security or SSI disability
        # or blindness finding as proof of incapacity.
        is_incapacitated = any_(
            person, period, ["is_disabled", "is_blind", "is_ssi_disabled"]
        ) | (person("social_security_disability", period) > 0)
        monthly_hours = (
            person("weekly_hours_worked", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        p = parameters(period).gov.states.ga.dch.medicaid.parent
        is_unemployed = monthly_hours <= p.principal_earner_max_hours
        earnings = person("earned_income", period)

        # 45 CFR 233.100(a)(3)(vi)(A) picks the principal earner "in a home in
        # which both parents of such child are living", not on one tax return.
        # Candidate: us-ga:medicaid-parent-principal-earner-hours
        # Parents with equal earnings both count, since the agency picks one.
        # An unresolved row is -1, so each lookup is masked below.
        first, second = co_resident_parent_indices(person, period)
        lives_with_both_parents = (first >= 0) & (second >= 0)
        named_parents_meet_ground = (
            is_incapacitated[first]
            | is_incapacitated[second]
            | (is_unemployed[first] & (earnings[first] >= earnings[second]))
            | (is_unemployed[second] & (earnings[second] >= earnings[first]))
        )

        dependent = person("is_tax_unit_dependent", period)
        is_filer = person("is_tax_unit_head_or_spouse", period) & ~dependent
        spouse = person("ssi_co_resident_spouse_index", period)
        has_spouse = is_filer & (spouse >= 0) & is_filer[spouse]
        highest_earnings = max_(
            tax_unit.max(where(is_filer, earnings, -np.inf)),
            tax_unit.max(where(has_spouse, earnings[spouse], -np.inf)),
        )
        meets_ground = is_incapacitated | (
            is_unemployed & (earnings == highest_earnings)
        )
        spouse_meets_ground = is_incapacitated[spouse] | (
            is_unemployed[spouse] & (earnings[spouse] == highest_earnings)
        )
        filers_meet_ground = tax_unit.any(
            (is_filer & meets_ground) | (has_spouse & spouse_meets_ground)
        )
        # The child of a filer without a spouse has an absent parent unless the
        # ids name two parents in the home.
        is_single_parent = tax_unit.any(
            person("is_single_parent_household", period) & ~has_spouse
        )

        is_child = person("is_medicaid_dependent_child", period)
        deprived = is_child & where(
            lives_with_both_parents,
            named_parents_meet_ground,
            is_single_parent | filers_meet_ground,
        )
        # Apply the same relationship test to the children who meet the
        # deprivation rule so a caretaker cannot qualify through a sibling.
        return cares_for_medicaid_child(person, period, deprived)
