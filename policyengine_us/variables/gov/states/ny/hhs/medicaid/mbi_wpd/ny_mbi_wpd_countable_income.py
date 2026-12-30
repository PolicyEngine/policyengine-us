from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    budget_income,
    work_expenses,
    net_income,
    spouse_income,
    ssi_related,
)


class ny_mbi_wpd_countable_income(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD net monthly income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 17,126,130,135-138,145,154-159
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=17",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/program/buy_in/docs/working_people_with_disabilities.pdf#page=6",
    )

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.ny.hhs.medicaid.mbi_wpd
        exclusions = gov.ssa.ssi.income.exclusions
        earned, unearned = budget_income(person, period, parameters)
        couple, index, spouse_earned, spouse_unearned = spouse_income(
            person, period, earned, unearned
        )
        joint = couple & ssi_related(person, period)[index]

        def combine(values, include):
            return values + where(include, values[index], 0)

        # A single general and earned disregard apply to the combined
        # budget. Each SSI-related worker can have their own work expenses.
        earned = earned + spouse_earned
        unearned = (
            unearned
            + spouse_unearned
            + person("ny_mbi_wpd_income_from_parents", period)
        )
        impairment_cost, blind_cost = work_expenses(person, period)
        budget = net_income(
            earned,
            unearned,
            exclusions,
            combine(impairment_cost, joint),
            combine(blind_cost, joint),
        )
        premiums = person("medicaid_eligibility_health_insurance_premiums", period)
        approved = max_(person("ny_mbi_wpd_pass_income", period), 0)
        child_support = where(
            person("age_in_month", period) < p.child_age_limit,
            person("child_support_received", period) * exclusions.child_support_share,
            0,
        )
        return max_(
            budget
            - combine(premiums, couple)
            - combine(approved, joint)
            - child_support,
            0,
        )
