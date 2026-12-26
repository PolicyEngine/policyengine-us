from policyengine_us.model_api import *


class ne_liheap_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP gross countable household income"
    defined_for = StateCode.NE
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/NE_Plan_2026.pdf#page=7",
        # 475 NAC 3-002.06 (pages 47-48).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=47",
        # 475 NAC 3-002.02(B), text in effect from July 28, 2026 (pages 29-30).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=29",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        # 476 NAC 2-002.01 incorporates SNAP's income treatment, but not
        # SNAP's net-income deductions or student/work eligibility tests.
        p = parameters(period).gov.usda.snap.income.sources
        person = spm_unit.members
        # The shared SNAP list counts all rental income as unearned. Take out
        # the roomer and boarder part, which is earned.
        room_and_board = person("ne_liheap_room_and_board_income", period)
        unearned = max_(add(person, period, p.unearned) - room_and_board, 0)
        # 475 NAC 3-002.02(B) also counts income that the model's shared SNAP
        # list leaves out. Skip a source the shared list already has, so that
        # adding one there cannot count it twice here. A loss in one source
        # does not offset another.
        ne = parameters(period).gov.states.ne.dhhs.liheap
        for source in ne.additional_unearned_income_sources:
            if source not in p.unearned:
                unearned = unearned + max_(person(source, period), 0)
        # The same 475 NAC 3-002.06(A)-(B) proration applies to unearned income.
        share = person("ne_liheap_income_share", period)
        unit_unearned = add(spm_unit, period, p.unearned_spm_unit)
        earned = spm_unit("ne_liheap_earned_income", period)
        # 475 NAC 3-002.04(B)(iv) offsets a farm loss against other countable
        # income. ne_liheap_earned_income has already taken it from other
        # self-employment income; the rest comes off the total, after the
        # earned income disregard (7 CFR 273.11(a)(2)(ii)(B)).
        farm_loss_left = max_(
            spm_unit("ne_liheap_farm_loss", period)
            - spm_unit("ne_liheap_self_employment_income", period),
            0,
        )
        # Annual inputs approximate the agency's anticipated income at the
        # application date. 475 NAC 3-002.08 compares a striker's income before
        # the strike with current income and counts the higher; the inputs do
        # not give the income before the strike, so it is not applied.
        total = earned + spm_unit.sum(unearned * share) + max_(unit_unearned, 0)
        return max_(total - farm_loss_left, 0)
