from policyengine_us.model_api import *


def _sum_after_student_disregard(spm_unit, period, parameters, earnings):
    person = spm_unit.members
    age_limit = parameters(
        period
    ).gov.states.va.dss.tanf.income.student_earnings_age_limit
    # Supply monthly_age as age on the first day of the month when known.
    age = person("age_in_month", period)
    head = person("is_household_head", period.this_year)
    relative = person("va_tanf_lives_with_parent_or_relative", period)
    # Under 18, the regulation leaves out only the head of household. It does
    # not define the term, so this reads it as the head of the student's own
    # unit: a unit with another adult, a spouse included, or with the named
    # head has someone else as its head. At 18, the manual covers the student
    # as an eligible child, who must live with a parent or relative.
    can_head = person("is_adult", period.this_year) | head
    someone_else_heads = person.spm_unit.sum(can_head) - can_head > 0
    disregard = (
        person("va_tanf_is_qualifying_student", period)
        & (age < age_limit)
        & ~head
        & (relative | ((age < 18) & someone_else_heads))
    )
    return spm_unit.sum(where(disregard, 0, earnings))


class va_tanf_earned_income_before_deductions(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF earned income after the student disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
        # TANF Manual 305.1 and 305.3 B.2, PDF pages 31–33, 51
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31",
        # TANF Transmittal 74, PDF pages 11–12
        "https://townhall.virginia.gov/L/GetFile.cfm?File=C%3A%2FTownHall%2Fdocroot%2FGuidanceDocs_Proposed%2F765%2FGDoc_DSS_6180_20220523.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_earned_income"])

    def formula_2004_09(spm_unit, period, parameters):
        # Use the earliest shared income categories for historical Virginia income.
        sources = parameters.gov.hhs.tanf.cash.income.sources.earned("2010-07-01")
        earnings = add(spm_unit.members, period, sources)
        return _sum_after_student_disregard(spm_unit, period, parameters, earnings)

    def formula_2010_07(spm_unit, period, parameters):
        earnings = spm_unit.members("tanf_gross_earned_income", period)
        return _sum_after_student_disregard(spm_unit, period, parameters, earnings)
