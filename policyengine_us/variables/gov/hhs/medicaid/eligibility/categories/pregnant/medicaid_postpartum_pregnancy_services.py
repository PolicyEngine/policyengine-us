from policyengine_us.model_api import *


class medicaid_postpartum_pregnancy_services(Variable):
    value_type = bool
    entity = Person
    label = "Protected pregnancy-related Medicaid services this month"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_5",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=3",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=18",
    )
    documentation = "The statutory minimum applies to people covered in any Medicaid group during pregnancy. In a state without the extension this protection alone does not establish continued full parent benefits."

    def formula(person, period, parameters):
        year = period.this_year
        original = person("medicaid_postpartum_original_group", year)
        # SHO 21-007 Q8 preserves an existing extension when another
        # pregnancy begins before the renewal date.
        state = person.household("state_code_str", year)
        p = parameters(year).gov.hhs.medicaid.eligibility.categories.pregnant
        return (
            (original != original.possible_values.NONE)
            & (~person("is_pregnant", year) | (p.postpartum_coverage[state] == 365))
            & (period.start.month <= person("medicaid_postpartum_last_month", year))
        )
