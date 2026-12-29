from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Georgia Medicaid parent and caretaker income limit"
    unit = "/1"
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2162/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2669/",
        # The note under the table leaves out one-person budget groups.
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a2/2026-family-limits/",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_I",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        parent = parameters(period.stop).gov.states.ga.dch.medicaid.parent
        if not parent.in_effect:
            return 0
        p = parent.income_limit
        size = person("medicaid_household_size", period)
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        higher_group = person.filled_array(False, dtype=bool)
        for group in ("infant", "young_child", "older_child", "pregnant"):
            category = f"is_{group}_for_medicaid"
            if category in categories.covered:
                higher_group = higher_group | person(f"{category}_nfc", period)
        if p.use_published_disregard:
            base, published, minimum = ga_parent_annual_limits(
                p, size, annual_fpg, categories.parent.fpl_disregard
            )
            ratio = where(higher_group, base, max_(published, minimum)) / annual_fpg
        else:
            extra_members = max_(size - p.amount.thresholds[-1], 0)
            monthly_limit = p.amount.calc(size) + extra_members * p.additional_person
            # Candidate: us-ga:medicaid-parent-current-poverty-guideline
            disregard = where(higher_group, 0, categories.parent.fpl_disregard)
            ratio = monthly_limit * MONTHS_IN_YEAR / annual_fpg + disregard
        # Appendix A2: "A Budget Group of One does not exist for Parent/Caretaker
        # with Child(ren) Medicaid".
        # Candidate: us-ga:medicaid-parent-one-person-budget-group
        return where(size >= p.amount.thresholds[0], ratio, -np.inf)


def ga_parent_annual_limits(p, size, annual_fpg, disregard):
    # 42 USC 1396a(e)(14)(I), 42 CFR 435.603(d)(4), Georgia manual §2669
    # step 4. The printed combined amount must cover the full disregard
    # when the parent standard is the highest applicable standard.
    # Candidate: us-ga:medicaid-parent-current-poverty-guideline
    extra = max_(size - p.amount.thresholds[-1], 0)
    base = (p.amount.calc(size) + extra * p.additional_person) * MONTHS_IN_YEAR
    published = (
        p.published_with_disregard.calc(size) + extra * p.published_additional_person
    ) * MONTHS_IN_YEAR
    return base, published, base + annual_fpg * disregard
