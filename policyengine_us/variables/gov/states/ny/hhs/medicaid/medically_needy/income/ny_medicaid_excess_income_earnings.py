from policyengine_us.model_api import *


class ny_medicaid_excess_income_earnings(Variable):
    value_type = float
    entity = Person
    label = (
        "New York family Medicaid earnings after the temporary Census wage exclusion"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    documentation = (
        "Use the monthly earnings input for a verified ADC budget before "
        "the work disregard. Add back depreciation, depletion, amortization "
        "and section 179 deductions to business profit when applicable. "
        "Deduct half the self-employment tax once."
    )
    reference = (
        # PDF pages 17,46
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=17",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.3",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        # PDF pages 58,62,70,75
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
    )

    def formula(person, period, parameters):
        return default_earnings(person, period)


def current_earnings(person, period):
    earned = person("ny_medicaid_excess_income_earnings", period)
    entered = person("ny_medicaid_excess_income_earnings_entered", period)
    if not entered.any():
        return earned
    return where(entered, earned, default_earnings(person, period))


def default_earnings(person, period):
    # Keep business losses from offsetting a separate wage source.
    census = max_(person("ny_medicaid_excess_income_temporary_census_wages", period), 0)
    wages = max_(person("employment_income", period) - census, 0)
    pretax = max_(person("pre_tax_health_insurance_premiums", period), 0)
    business = add(
        person,
        period,
        [
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ],
    )
    business = max_(business - person("self_employment_tax_ald_person", period), 0)
    rent = max_(person("ssi_rental_income", period), 0)
    return max_(wages - pretax, 0) + business + rent
