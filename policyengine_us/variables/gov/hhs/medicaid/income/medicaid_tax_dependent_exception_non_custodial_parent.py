from policyengine_us.model_api import *


class medicaid_tax_dependent_exception_non_custodial_parent(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid MAGI tax-dependent exception for a child claimed by a non-custodial parent"
    documentation = (
        "The child lives with one parent and is claimed by the other. "
        "Under 42 CFR 435.603(f)(2)(iii) and (3) the child uses the "
        "non-filer household at home. Under (f)(1) the claiming parent "
        "still counts the child, while the resident parent does not."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(2)(iii)"
    )
