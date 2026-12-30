from policyengine_us.model_api import *


class nj_cdcc_residency_months(Variable):
    value_type = int
    entity = TaxUnit
    label = "Months of New Jersey residence for the child and dependent care credit"
    documentation = (
        "For part-year residents, enter 0 to 12 months of New Jersey residence. "
        "Count a partial month of 15 days or more. The default of 12 gives "
        "the full credit. Enter nj_agi and nj_taxable_income from the New "
        "Jersey return too, or the model uses annual income for the match rate."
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
