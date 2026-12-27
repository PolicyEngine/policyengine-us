from policyengine_us.model_api import *


class ma_liheap_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts LIHEAP income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    documentation = (
        "Annual gross household income counted for the Massachusetts Home "
        "Energy Assistance Program. Each counted source maps to a row ticked "
        "in the state plan's countable income checklist. Wages count before "
        "deductions, and each net business, rental and other source is "
        "floored at zero. Income of members under 18 is excluded. Social "
        "Security counts before the Medicare premium is taken out. State "
        "cash assistance (TAFDC, EAEDC and the state supplement to SSI) "
        "counts as income. Capital gains are not counted. Supply this amount "
        "directly when the detailed program amount is known."
    )
    reference = (
        "https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap",
        "https://www.mass.gov/news/enrollment-now-open-for-massachusetts-home-energy-assistance-program",
        # Sections 1.8-1.9, PDF pages 6-7.
        "https://liheapch.acf.gov/docs/2026/state-plans/MA_Plan_2026.pdf#page=6",
        # Sections 1.8-1.9, PDF pages 6-7.
        "https://liheapch.acf.gov/docs/2027/state-plans/MA_Plan_2027.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.doer.liheap.income
        person = spm_unit.members
        earned = 0
        for source in p.sources.earned:
            earned = earned + max_(person(source, period), 0)
        unearned = 0
        for source in p.sources.unearned:
            unearned = unearned + max_(person(source, period), 0)
        # No Massachusetts HEAP source names the state supplement to SSI; it
        # counts as cash assistance under the gross income basis of section
        # 1.8.
        supplement = person("ma_state_supplement", period)
        # The administering agency counts "the combined gross annual income
        # of residents 18 and older", so a younger member's earnings, benefits
        # and supplement are left out.
        counted = person("age", period) >= p.min_age
        personal_income = where(counted, earned + unearned + supplement, 0)
        # Section 1.9 ticks TANF and General Assistance benefits, which cover
        # TAFDC and EAEDC. Each grant is paid to the household and is added
        # once.
        assistance = add(spm_unit, period, ["tanf", "ma_eaedc"])
        return spm_unit.sum(personal_income) + assistance
