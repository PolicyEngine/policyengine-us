from policyengine_us.model_api import *


class wi_medicaid_ltss_social_security_cola_disregard(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin Medicaid LTSS temporary Social Security COLA disregard"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly temporary Social Security Cost-of-Living Adjustment (COLA) "
        "disregard for Wisconsin SSI-related medically needy spenddown "
        "budgeting under Approved Wisconsin State Plan SPA WI-25-0005 p. 90 "
        "and Wisconsin MEH § 15.3.35. Applies from the COLA payment month "
        "(January) until the month in which new Federal Poverty Level (FPL) "
        "amounts take effect (February 1 for new applications; March 1 for "
        "ongoing cases). When explicitly supplied (>= 0), deducts that exact "
        "monthly COLA amount in Wisconsin medically needy budgeting (including "
        "February for ongoing cases). When omitted (-1), automatically "
        "disregards the current-year Social Security COLA increase derived "
        "from annual social_security benefits and gov.ssa.cola_history.rate "
        "(or prior-year social_security when supplied) in months before the "
        "new FPL/MNIL takes effect. A monthly formula resets this input to "
        "-1 in unspecified months."
    )
    reference = (
        "https://www.dhs.wisconsin.gov/mandatoryreports/mastateplan/macproforms.pdf#page=90",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/15/15.3.htm#15.3.35",
    )

    def formula(person, period, parameters):
        return -1
