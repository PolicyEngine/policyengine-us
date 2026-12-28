from policyengine_us.model_api import *


class ut_ccap_self_employment_profit(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP net profit in monthly self-employment records"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    documentation = (
        "Utah checks work at application and yearly review. Between reviews, "
        "enter the records from that determination or omit these inputs. "
        "Business records require all three preceding months. For both a job "
        "and a business, report the split in ut_ccap_weekly_self_employment_hours. "
        "Self-employment earnings after expenses for the hours "
        "reported in ut_ccap_self_employment_hours in the same month."
    )
    reference = "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65"
