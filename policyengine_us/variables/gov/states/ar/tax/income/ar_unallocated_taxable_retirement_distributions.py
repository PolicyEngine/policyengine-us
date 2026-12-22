from policyengine_us.model_api import *


class ar_unallocated_taxable_retirement_distributions(Variable):
    value_type = float
    entity = Person
    label = "Arkansas unallocated taxable retirement account distributions"
    documentation = (
        "Taxable retirement distributions supplied through the aggregate "
        "taxable_retirement_distributions variable in excess of its "
        "component IRA, 401(k), 403(b), SEP, and Keogh inputs."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-4/section-26-51-404/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        components = add(
            person,
            period,
            [
                "taxable_ira_distributions",
                "taxable_401k_distributions",
                "taxable_sep_distributions",
                "taxable_403b_distributions",
                "keogh_distributions",
            ],
        )
        return max_(
            person("taxable_retirement_distributions", period) - components,
            0,
        )
