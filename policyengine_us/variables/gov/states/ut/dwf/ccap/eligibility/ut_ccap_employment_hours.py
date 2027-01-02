from policyengine_us.model_api import *


class ut_ccap_employment_hours(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP hours in current employee records"
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.UT
    default_value = -1
    documentation = (
        "Utah checks work at application and yearly review. Between reviews, "
        "enter the records from that determination or omit these inputs. "
        "Business records require all three preceding months. For both a job "
        "and a business, report the split in ut_ccap_weekly_self_employment_hours. "
        "Total employee hours in the eligibility month. Supply the gross "
        "pay for those same hours in ut_ccap_employment_pay. "
        "A value of -1 means hours were not reported."
    )
    reference = "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=2"
