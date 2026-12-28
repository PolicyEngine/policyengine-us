from policyengine_us.model_api import *


class ut_ccap_employment_pay(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP gross pay in current employee records"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    documentation = (
        "Utah checks work at application and yearly review. Between reviews, "
        "enter the records from that determination or omit these inputs. "
        "Business records require all three preceding months. For both a job "
        "and a business, report the split in ut_ccap_weekly_self_employment_hours. "
        "Gross pay for the hours reported in ut_ccap_employment_hours "
        "in the same month."
    )
    reference = "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=2"
