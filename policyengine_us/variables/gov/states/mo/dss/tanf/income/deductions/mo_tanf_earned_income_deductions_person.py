from policyengine_us.model_api import *


class mo_tanf_earned_income_deductions_person(Variable):
    value_type = float
    entity = Person
    label = "Missouri TANF earned income deductions for one earner"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-15-30/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # 13 CSR 40-2.310(9)(A) and (9)(D) apply the disregards to each
        # participant's earned income separately; DSS Manual
        # 0210.015.30.10: "If more than one person has earned income,
        # apply the $30 plus 1/3 disregard to each person's net income."
        p = parameters(period).gov.states.mo.dss.tanf.earned_income_disregard
        gross_earned = person("mo_tanf_gross_earned_income_person", period)
        # Not an active TA participant when employment began (DSS Manual
        # 0210.015.30.10): deduct the standard work exemption first, then
        # $30, then one-third of the remainder. The one-third ends after four
        # consecutive months and the $30 after the next eight (DSS Manual
        # 0210.015.30.15). The work exemption has no limit.
        months = person("mo_tanf_months_since_thirty_plus_one_third_began", period)
        thirty_plus = p.thirty_plus_one_third
        work_expense = min_(gross_earned, p.amount)
        after_work_expense = gross_earned - work_expense
        thirty = min_(after_work_expense, thirty_plus.flat_amount) * (
            months < thirty_plus.flat_amount_max_months
        )
        one_third = (
            (after_work_expense - thirty)
            * thirty_plus.percentage
            * (months < thirty_plus.one_third_max_months)
        )
        new_applicant = work_expense + thirty + one_third
        # DSS Manual 0210.015.30.10 bars the $30 plus one-third after the
        # two-thirds disregard runs out, until 12 months off assistance.
        used_up = (
            person("mo_tanf_two_thirds_disregard_months_used", period)
            >= p.two_thirds_disregard.max_months
        )
        # Active TA participant when employment began (DSS Manual
        # 0210.015.30.20; 13 CSR 40-2.310(9)(D)): apply the two-thirds
        # disregard to gross earnings first, then the work exemption.
        two_thirds = gross_earned * p.two_thirds_disregard.percentage
        participant = two_thirds + min_(gross_earned - two_thirds, p.amount)
        qualifies = person("mo_tanf_qualifies_for_two_thirds_disregard", period)
        return select(
            [qualifies, used_up], [participant, work_expense], default=new_applicant
        )
