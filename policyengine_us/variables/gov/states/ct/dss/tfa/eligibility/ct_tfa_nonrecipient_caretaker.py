from policyengine_us.model_api import *


class ct_tfa_nonrecipient_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Connecticut TFA nonrecipient caretaker"
    definition_period = MONTH
    documentation = (
        "Set for a non-parent relative or guardian who cares for a child "
        "in the unit and is excluded from TFA assistance for themselves."
    )
    reference = (
        "https://portal.ct.gov/dss/knowledge-base/articles/cash-assistance/temporary-family-assistance?language=en_US",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm8---special-programs-saga-jobs-first-program/8540_25.doc?rev=0fe56aaa7a544d7d84b996596ef1d8cf",
    )
    defined_for = StateCode.CT
