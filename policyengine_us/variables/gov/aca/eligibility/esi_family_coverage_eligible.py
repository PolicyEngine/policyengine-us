from policyengine_us.model_api import *


class esi_family_coverage_eligible(Variable):
    value_type = bool
    entity = Person
    label = "May enroll in a tax unit head's or spouse's employer family coverage"
    documentation = (
        "Whether the person may enroll, because of their relationship to the "
        "employee, in the family coverage that a tax unit head's or spouse's "
        "employer offers (esi_family_coverage_offered). Defaults to true. "
        "Set it to false for a tax unit member the plan does not cover, such "
        "as a dependent parent or an adult child the plan excludes; that "
        "member is then not barred from the premium tax credit by the family "
        "offer. The flag applies to every family offer from a head or spouse "
        "in the tax unit, so set it to false only when the person can join "
        "none of them."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(2)",
    )
