from policyengine_us.model_api import *


class wi_shares_certified_exempt_from_activity(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Shares certified exemption from an approved activity"
    definition_period = MONTH
    defined_for = StateCode.WI
    documentation = (
        "Whether a doctor, physician assistant, nurse practitioner, psychiatrist "
        "or psychologist has stated in writing that a condition keeps this parent "
        "both from an approved activity and from caring for the child. Enter true "
        "for the parent with the condition, for the year or for each month. "
        "Without it the parent needs an activity. It counts from January 2026 and "
        "only while another parent of the child at home is in an approved activity."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/201_252/201.pdf#page=5",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=44",
    )
