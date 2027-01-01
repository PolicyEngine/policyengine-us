from policyengine_us.model_api import *


class la_fitap_support_for_excluded_recipient(Variable):
    value_type = bool
    entity = Person
    label = "All support recorded on this person belongs to an excluded Louisiana FITAP SSI recipient"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.LA
    documentation = (
        "Enter a child's support with that child whenever possible. Otherwise, "
        "set this to true on the adult reporting the support only if all support "
        "recorded on that adult for the year belongs solely to an excluded SSI "
        "recipient. False gives no information about the beneficiary."
    )
    # LAC 67:III.1229(A)(27) and FITAP Manual B-620-8 and B-620-49.
    reference = (
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
        "https://public.powerdms.com/LADCFS/documents/399052",
    )
