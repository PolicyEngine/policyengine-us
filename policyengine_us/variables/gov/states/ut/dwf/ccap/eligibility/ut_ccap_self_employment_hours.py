from policyengine_us.model_api import *


class ut_ccap_self_employment_hours(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP hours in monthly self-employment records"
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.UT
    default_value = -1
    documentation = (
        "Utah checks work at application and yearly review. Between reviews, "
        "enter the records from that determination or omit these inputs. "
        "Business records require all three preceding months. For both a job "
        "and a business, report the split in ut_ccap_weekly_self_employment_hours. "
        "Total self-employment hours for the month, including zero if "
        "no business hours were worked. Supply the profit for those "
        "hours in ut_ccap_self_employment_profit. A value of -1 "
        "means hours were not reported."
    )
    reference = "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65"
