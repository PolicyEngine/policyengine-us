from policyengine_us.model_api import *


class medicaid_expenditure_month(Variable):
    value_type = bool
    entity = Person
    label = "Month of regular Medicaid coverage for allocating annual expenditures"
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/#v",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=10",
    )
    documentation = "Used only when no positive monthly dollar distribution is available. Distribute annual cost over covered months. If only annual eligibility is available, assume continuous coverage."

    def formula(person, period, parameters):
        year = period.this_year
        fraction = person("medicaid_transitional_coverage_fraction", year)
        family = period.start.month <= np.rint(fraction * MONTHS_IN_YEAR)
        regular = person("medicaid_covered_in_month_if_enrolled", period)
        partial = person("medicaid_part_year_family_coverage", year)
        if partial.any():
            regular = where(
                partial,
                regular & person("tn_ecf_choices_worker_eligible", period),
                regular,
            )
        return family | regular
