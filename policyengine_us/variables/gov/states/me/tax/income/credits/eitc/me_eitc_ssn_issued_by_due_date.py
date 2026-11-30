from policyengine_us.model_api import *


class me_eitc_ssn_issued_by_due_date(Variable):
    value_type = bool
    entity = Person
    label = "SSN issued by the federal return due date for the Maine EITC"
    documentation = (
        "Whether the person's Social Security number was issued on or before "
        "the due date of the federal return for the tax year. When issuance "
        "timing is unknown, assume the number was issued by the due date."
    )
    definition_period = YEAR
    default_value = True
    reference = "https://legislature.maine.gov/statutes/36/title36sec5219-S.html"
