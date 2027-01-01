from policyengine_us.model_api import *


class wi_shares_certified_exempt_from_activity(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Shares certified exemption from an approved activity"
    definition_period = MONTH
    defined_for = StateCode.WI
    documentation = (
        "Whether a certified condition prevents this parent from both "
        "participating in an approved activity and caring for the child. "
        "The other parent must participate in an approved activity."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/201_252/201.pdf#page=5",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=44",
    )
