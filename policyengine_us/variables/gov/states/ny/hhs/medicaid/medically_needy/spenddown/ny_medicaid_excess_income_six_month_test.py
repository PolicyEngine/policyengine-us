from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._account import (
    inside_election,
    monthly_account,
)


class ny_medicaid_excess_income_six_month_test(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid six-month excess income test for a period starting this month"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=202",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/excess_income.htm",
        # PDF pages 5,7,12-13
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
        term = person("ny_medicaid_excess_income_budget_months", period)
        elected = term == p.full_coverage_months
        # A single bill can satisfy the entire period without an admission.
        bills = max_(person("medicaid_family_medically_needy_expenses", period), 0)
        paid = max_(person("ny_medicaid_excess_income_paid_credit", period), 0)
        unpaid = max_(person("ny_medicaid_excess_income_unpaid_credit", period), 0)
        start = elected | ((term == 0) & ((bills + paid + unpaid) > 0))
        if not start.any():
            return False
        start = start & ~inside_election(person, period, p.full_coverage_months)
        liability = np.zeros(person.count)
        after_credits = np.zeros(person.count)
        reconciled = np.zeros(person.count)
        period_bills = np.zeros(person.count)
        deposits = np.zeros(person.count)
        for offset in range(p.full_coverage_months):
            month = period.offset(offset, "month")
            excess = person("ny_medicaid_family_medically_needy_spend_down", month)
            if elected.any():
                # A claims credit carried across failed outpatient tests
                # can reduce the six-month liability only once.
                account = monthly_account(person, month, parameters)
                due = account.before_claims_credit
                if offset == 0:
                    reconciled = account.claims_balance
                else:
                    reconciled = reconciled + max_(
                        person(
                            "ny_medicaid_excess_income_reconciliation_credit", month
                        ),
                        0,
                    )
            else:
                due = excess
            # With only the current calendar year supplied, project December's
            # excess. Missing next-year data cannot erase a six-month liability.
            if month.start.year == period.start.year:
                last_excess = excess
            else:
                supplied = (
                    person.household("state_code", month.this_year) == StateCode.NY
                )
                excess = where(supplied, excess, last_excess)
                due = where(supplied, due, last_excess)
            liability = liability + excess
            after_credits = after_credits + due
            period_bills = period_bills + max_(
                person("medicaid_family_medically_needy_expenses", month), 0
            )
            deposits = deposits + max_(
                person("ny_medicaid_excess_income_pay_in", month), 0
            )
        # Do not reuse a month of ordinary outpatient bills across overlapping windows.
        # Pool separate monthly submissions only for a declared six-month period.
        remaining = max_(after_credits - reconciled, 0)
        met = (period_bills >= remaining) | (deposits >= remaining)
        single_bill = bills + paid + unpaid >= liability
        return start & (liability > 0) & (single_bill | (elected & met))
