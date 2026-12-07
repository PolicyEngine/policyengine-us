from policyengine_us.model_api import *


class nh_medicaid_ltss_allowable_income_deductions(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire Medicaid LTSS allowable nursing facility income deductions"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped allowable deductions subtracted when computing New "
        "Hampshire nursing-facility net income under N.H. Code Admin. R. "
        "He-W 854.02(f)(3), He-W 854.20, and He-W 854.21 (including verified "
        "court-ordered support/payments and dependent allocations)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-854.02",
        "https://gc.nh.gov/rules/state_agencies/he-w800.html",
    )

    def formula(person, period, parameters):
        # Formula prevents a one-month deduction from carrying into later months.
        return 0
