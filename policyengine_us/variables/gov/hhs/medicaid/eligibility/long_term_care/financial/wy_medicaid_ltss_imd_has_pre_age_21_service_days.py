from policyengine_us.model_api import *


class wy_medicaid_ltss_imd_has_pre_age_21_service_days(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Wyoming State Hospital IMD stay includes qualifying pre-age-21 service days in birthday month"
    documentation = (
        "Set to True when a Wyoming State Hospital inpatient who attains age 21 "
        "during the month (or on the last day of the prior month for a 1st-of-month "
        "birthday) received qualifying inpatient psychiatric services before turning "
        "21 in that same month without continuing past age 21 (42 U.S.C. § 1396d(h)(1)(C); "
        "WY State Plan Att. 2.6-A p. 41). A patient first admitted after turning 21 "
        "does not qualify."
    )
    default_value = False
