from policyengine_us.model_api import *


def _earnings_after_work_expense(spm_unit, period):
    # OAC 340:10-3-33(1) deducts a work expense from each member's earnings.
    person = spm_unit.members
    member = person("ok_tanf_is_assistance_unit_member", period)
    return spm_unit.sum(
        member * person("ok_tanf_earned_income_after_work_expense_person", period)
    )


def program_pay(spm_unit, period):
    if (period.start.year, period.start.month) < (2020, 7):
        return spm_unit.filled_array(0.0)
    person = spm_unit.members
    member = person("ok_tanf_is_assistance_unit_member", period)
    wages = person("ok_tanf_subsidized_employment_wages", period)
    # A gross program-only entry cannot exceed pay left after the student
    # exclusion and the earner's single work expense.
    remaining = person("ok_tanf_earned_income_after_work_expense_person", period)
    return spm_unit.sum(member * min_(max_(wages, 0), remaining))


def ordinary_countable_earned_income(spm_unit, period, parameters):
    # OAC 340:10-3-33(2) exempts half of nonprogram pay after work expenses.
    rate = parameters(period).gov.states.ok.dhs.tanf.income.disregard.rate
    program = program_pay(spm_unit, period)
    other = _earnings_after_work_expense(spm_unit, period) - program
    return program + other * (1 - rate)


class ok_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-33",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-31.1",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
        # PDF pages 63, 65
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=63",
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        # The income of somebody on SSI doesn't count: 2022 packet, item 15
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        after_work_expense = _earnings_after_work_expense(spm_unit, period)
        rate = parameters(period).gov.states.ok.dhs.tanf.income.disregard.rate
        eid_eligible = spm_unit("ok_tanf_eid_eligible", period)
        disregard = where(eid_eligible, after_work_expense * rate, 0)
        return max_(after_work_expense - disregard, 0)

    def formula_2020_07_01(spm_unit, period, parameters):
        # OAC 340:10-3-31.1: a recipient who starts work can have all earnings
        # disregarded for up to three months.
        temporary_disregard = spm_unit("ok_tanf_temporary_disregard_eligible", period)
        ordinary_earned = ordinary_countable_earned_income(spm_unit, period, parameters)
        return where(temporary_disregard, 0, ordinary_earned)
