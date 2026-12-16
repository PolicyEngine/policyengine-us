from policyengine_us.model_api import *


class ma_commonhealth_consecutive_years(Variable):
    entity = Person
    value_type = int
    label = "Consecutive years enrolled in MassHealth CommonHealth at renewal"
    definition_period = MONTH
    reference = "https://www.mass.gov/doc/eligibility-operations-memo-23-19-updated-changes-to-masshealth-commonhealth-eligibility-for-seniors-0/download#page=1"
    defined_for = StateCode.MA
