from policyengine_us.model_api import *


class offered_esi(Variable):
    value_type = bool
    entity = Person
    label = "Offered an eligible employer-sponsored plan by own employer"
    documentation = (
        "Whether the person's own employer offers them, as an employee, an "
        "eligible employer-sponsored plan that is minimum essential coverage "
        "for the year, whether or not they enroll. Describe the offer's cost "
        "in esi_self_only_required_contribution and, when the plan also "
        "covers the employee's spouse and dependents, in "
        "esi_family_coverage_offered and esi_family_required_contribution."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        "https://www.law.cornell.edu/uscode/text/26/5000A#f_2",
    )
