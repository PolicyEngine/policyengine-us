from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    net_income,
    spouse_income,
    ssi_related,
)


def _student_exclusion(person, period, parameters):
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    student = person("is_full_time_student", period.this_year) & (
        person("age", period.this_year) < p.age_limit
    )
    if not student.any():
        return np.zeros(person.count)
    prior = sum(
        np.clip(person("ny_mbi_wpd_earned_income", period.offset(-i)), 0, p.amount)
        for i in range(1, period.start.month)
    )
    earned = person("ny_mbi_wpd_earned_income", period)
    return where(student, min_(np.clip(earned, 0, p.amount), max_(p.cap - prior, 0)), 0)


class ny_mbi_wpd_countable_income(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD net monthly income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 130,135-138,145,154-159
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=130",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/program/buy_in/docs/working_people_with_disabilities.pdf#page=6",
    )

    def formula(person, period, parameters):
        exclusions = parameters(period).gov.ssa.ssi.income.exclusions
        couple, index, spouse_earned, spouse_unearned = spouse_income(person, period)
        joint = couple & ssi_related(person, period)[index]

        def combine(values, include):
            return values + where(include, values[index], 0)

        # A single general and earned disregard apply to the combined
        # budget. Each SSI-related worker can have their own work expenses.
        student = _student_exclusion(person, period, parameters)
        earned = max_(person("ny_mbi_wpd_earned_income", period) - student, 0)
        earned = earned + max_(spouse_earned - where(joint, student[index], 0), 0)
        unearned = (
            add(
                person,
                period,
                ["ssi_unearned_income", "ny_mbi_wpd_income_from_parents"],
            )
            + spouse_unearned
        )
        blind = person("is_blind", period.this_year)
        impairment_cost = where(
            blind,
            0,
            max_(person("medicaid_ltss_impairment_related_work_expenses", period), 0),
        )
        blind_cost = where(
            blind, max_(person("medicaid_ltss_blind_work_expenses", period), 0), 0
        )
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
            person("is_child", period.this_year),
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
