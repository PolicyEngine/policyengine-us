from policyengine_us.model_api import *


class la_ccap_certified_while_seeking_work(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = False
    label = "Household holds Louisiana's 90-day child care certification while a parent seeks work or training"
    documentation = (
        "Enter true for each month the household is certified for child care "
        "aid because the head of household is actively seeking employment or "
        "training. Louisiana grants this certification for 90 days, normally "
        "three months, and cannot grant it again within 24 months. If the 90 "
        "days touch four calendar months, enter the three that hold most of "
        "them. For an exact amount, enter every month that the 90 days touch, "
        "and for a month with fewer paid days each child's paid days as "
        "la_ccap_monthly_days. A month without its own entry counts as false. Leave "
        "meets_ccdf_activity_test false because it reports the activity test "
        "for the whole year. This monthly entry counts from October 2020 onward."
    )
    reference = (
        "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=22",
        "https://doe.louisiana.gov/docs/default-source/child-care-providers/b-1110-eligibility-factor--employment-and-training.pdf#page=5",
    )
    defined_for = StateCode.LA
