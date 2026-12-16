from policyengine_us.model_api import *


class medicaid_family_medically_needy_coverage_months(Variable):
    value_type = int
    entity = Person
    label = "Months meeting the family Medicaid medically needy test"
    definition_period = YEAR
    documentation = (
        "Florida initial spenddown, before priority for other "
        "Medicaid categories. Count a month if coverage starts during it. "
        "An applicant meeting spenddown while pregnant keeps coverage "
        "through year end under the model's annual pregnancy status. "
        "Prior-year pregnancy coverage is not inferred from postpartum days."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=16",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.904",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        in_fl = state == "FL"
        if not in_fl.any():
            return 0

        groups = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        parent = groups.parent[state].astype(bool) & person(
            "is_medicaid_caretaker_of_dependent_child", period
        )
        pregnant = groups.pregnant[state].astype(bool) & person("is_pregnant", period)
        protected = np.zeros(state.shape, dtype=bool)
        months = np.zeros(state.shape, dtype=int)
        for month in period.get_subperiods(MONTH):
            child = groups.child.child[state].astype(bool) & (
                person("monthly_age", month) < groups.child.age_limit[state]
            )
            florida = in_fl & person(
                "fl_medicaid_family_medically_needy_eligible", month
            )
            qualifies = (child | parent | pregnant) & florida
            # CMS SHO 21-007 Q9. A new spenddown is not required during
            # the rest of pregnancy and the protected postpartum period.
            protected = protected | (pregnant & qualifies)
            months = months + (qualifies | protected)
        return months
