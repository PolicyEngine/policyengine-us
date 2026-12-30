from policyengine_us.model_api import *


class nc_lieap_has_other_listed_benefit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NC
    label = "Gets another benefit on North Carolina's LIEAP medical deduction list"
    documentation = (
        "Whether this person gets a benefit that brings the standard medical "
        "deduction and that the model doesn't test: a railroad pension with "
        "Medicare, Federal Employees' Compensation Act payments for a permanent "
        "disability, Medicaid based on disability, or SSI or Social Security "
        "disability that is approved but not yet paid. The model tests age 60 and "
        "the manual's other benefits and statuses by itself."
    )
    reference = (
        # Section 300.09 B.4.a (page 13).
        "https://policies.ncdhhs.gov/wp-content/uploads/EP-300-5.1.2026.pdf#page=13",
    )
