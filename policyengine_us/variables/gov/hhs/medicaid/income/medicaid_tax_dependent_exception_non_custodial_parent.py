from policyengine_us.model_api import *


class medicaid_tax_dependent_exception_non_custodial_parent(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid MAGI tax-dependent exception for a child claimed by a non-custodial parent"
    documentation = (
        "True for a child under 19 who lives with one parent and is claimed "
        "by the other. The child uses the non-filer household and does not "
        "count in the resident parent's tax household for Medicaid and CHIP."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(2)(iii)"
    )
