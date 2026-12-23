from policyengine_us.model_api import *


class esi_family_coverage_offered(Variable):
    value_type = bool
    entity = Person
    label = "Own employer's plan also offers coverage to spouse and dependents"
    documentation = (
        "Whether the eligible employer-sponsored plan the person's own "
        "employer offers them (offered_esi) also lets them enroll their "
        "spouse and dependents, the related individuals in their tax family. "
        "Enter the employee's required contribution for that coverage in "
        "esi_family_required_contribution; for taxable years beginning before "
        "2023, affordability for related individuals uses the self-only "
        "contribution instead. Set esi_family_coverage_eligible to false for "
        "a tax unit member the plan does not cover, such as a dependent "
        "parent or an adult child the plan excludes."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(2)",
    )
