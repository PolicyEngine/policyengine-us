from policyengine_us.model_api import *


class medicaid_tax_dependent_exception_non_custodial_parent(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid MAGI tax-dependent exception for a child claimed by a non-custodial parent"
    documentation = (
        "The child is under 19 and lives with one parent. The other parent "
        "claims the child without the parent who lives with the child. "
        "Under 42 CFR 435.603(f)(2)(iii) and (3) the child uses the "
        "non-filer household at home. Under (i) the child still qualifies if "
        "the claiming return's income is below the poverty guideline. Under "
        "(f)(1) the claiming parent "
        "still counts the child. The resident parent counts the child only "
        "if the non-filer rules of (f)(3) apply to that parent."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(2)(iii)"
    )
