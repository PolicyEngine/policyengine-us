from policyengine_us.model_api import *


class nj_cdcc_residency_months(Variable):
    value_type = int
    entity = TaxUnit
    label = "Months of New Jersey residence for the child and dependent care credit"
    documentation = (
        "Number of New Jersey residency months for the child and dependent care "
        "credit, from 0 to 12. Count a partial month of 15 days or more. "
        "Defaults to a full year."
    )
    unit = "month"
    default_value = MONTHS_IN_YEAR
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        # N.J.S.A. 54A:4-17(d).
        "https://pub.njleg.gov/bills/2018/PL18/45_.PDF#page=5",
        "https://pub.njleg.gov/bills/2020/PL21/308_.PDF#page=1",
    )
