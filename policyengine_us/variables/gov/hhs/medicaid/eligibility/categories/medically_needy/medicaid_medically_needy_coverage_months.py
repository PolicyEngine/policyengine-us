from policyengine_us.model_api import *


class medicaid_medically_needy_coverage_months(Variable):
    value_type = int
    entity = Person
    label = "Months meeting a medically needy Medicaid budget"
    documentation = (
        "Aged, blind or disabled (ABD) applicants use the existing annual "
        "SSI budget proxy. Family pathways use distinct "
        "budgets. Concurrent pathways cover the same month only once."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/part-435/subpart-D",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(i)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-42/section-435.845#p-435.845(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
    )

    def formula(person, period, parameters):
        ssi_budget = meets_abd_budget(person, period, parameters)
        family_months = person(
            "medicaid_family_medically_needy_coverage_months", period
        )
        return where(ssi_budget, MONTHS_IN_YEAR, family_months)


def meets_abd_budget(person, period, parameters):
    state = person.household("state_code_str", period)
    groups = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
    # A family category cannot open an SSI budget the state does not offer.
    senior = person("is_ssi_aged", period) & groups.senior[state].astype(bool)
    disability = (
        person("is_ssi_disabled", period) | person("is_blind", period)
    ) & groups.disabled[state].astype(bool)
    return (senior | disability) & person(
        "meets_medicaid_medically_needy_limits", period
    )
