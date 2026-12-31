from policyengine_us.model_api import *


class nc_lieap_has_other_listed_benefit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NC
    label = "Gets another benefit on North Carolina's LIEAP medical deduction list"
    documentation = (
        "Whether this person has a benefit or status that brings the standard "
        "medical deduction and that the model doesn't test: a pension under the "
        "Railroad Retirement Act of 1974 with Medicare eligibility, Federal "
        "Employees' Compensation Act payments for a disability that is permanent "
        "under the Social Security Act, Medicaid based on disability, disability or "
        "blindness payments under title I, II, XIV or XVI of the Social Security "
        "Act that are approved but not yet paid, or being the disabled surviving "
        "spouse or child of a veteran who wasn't disabled. The model tests age 60, "
        "SSI, Social Security disability, a total VA disability rating, disabled "
        "survivors of a disabled veteran, and state or local disability retirement "
        "for a permanent disability by itself."
    )
    reference = (
        # Section 300.09 B.4.a (page 13).
        "https://policies.ncdhhs.gov/wp-content/uploads/EP-300-5.1.2026.pdf#page=13",
    )
