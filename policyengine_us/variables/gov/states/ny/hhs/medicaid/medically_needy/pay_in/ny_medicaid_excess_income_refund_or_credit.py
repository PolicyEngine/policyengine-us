from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._account import (
    inside_election,
    monthly_account,
)


class ny_medicaid_excess_income_refund_or_credit(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid district refund or credit due for the pay-in period starting this month"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        # PDF pages 7-10,16-17
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=7",
    )
    documentation = "Evaluate at the start of the elected period after all covered claims are available. Enter an amount applied forward only when the district actually credits it."

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
        term = clip(
            person("ny_medicaid_excess_income_budget_months", period),
            1,
            p.full_coverage_months,
        )
        deposits = np.zeros(person.count)
        expenses = np.zeros(person.count)
        claims = np.zeros(person.count)
        for offset in range(p.full_coverage_months):
            active = term > offset
            if not active.any():
                break
            month = period.offset(offset, "month")
            # Include only funds drawn from the district account. Ordinary
            # paid and unpaid medical bills reduce liability but are not cash.
            account = monthly_account(person, month, parameters)
            payment = max_(person("ny_medicaid_excess_income_pay_in", month), 0)
            deposits = deposits + active * (payment + account.applied_credit)
            expenses = expenses + active * max_(
                person("ny_medicaid_excess_income_subsequent_expenses", month), 0
            )
            claims = claims + active * max_(
                person("ny_medicaid_excess_income_claims_paid", month), 0
            )
        # A later noncovered expense takes priority and any excess becomes credit.
        # An implicit award blocks another award, but its settlement does
        # not collect future deposits. Only a declared term pools payments.
        continuing = inside_election(
            person, period, p.full_coverage_months, include_automatic=False
        )
        return where(
            (deposits > 0) & ~continuing,
            expenses + max_(deposits - expenses - claims, 0),
            0,
        )
