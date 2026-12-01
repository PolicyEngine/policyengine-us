from policyengine_us.model_api import *


class surviving_spouse_joint_return_child_id(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "Person ID of a qualifying child or stepchild filing jointly"
    documentation = (
        "Enter the unique nonzero person_id of a co-resident son, daughter, "
        "stepson or stepdaughter in another tax unit who would qualify as "
        "the filer's dependent after waiving the joint-return, gross-income "
        "and dependent-filer tests. The input confirms the relationship and "
        "remaining dependency tests, including support. Use 0 when no such "
        "child is known."
    )
    reference = "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=15"
