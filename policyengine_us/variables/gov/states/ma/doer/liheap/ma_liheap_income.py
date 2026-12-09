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
        "Energy Assistance Program. The state plan's countable income "
        "checklist is the only published list of income types, so each "
        "counted source maps to a ticked row. Wages count before deductions, "
        "and each net business, rental and other source is floored at zero. "
        "Earnings of members under 18 are excluded. Social Security counts "
        "before the Medicare premium is taken out. State cash assistance "
        "(TAFDC, EAEDC and the state supplement to SSI) counts as income. "
        "Capital gains are not counted. Supply this amount directly when the "
        "detailed program amount is known."
    )
    reference = (
        "https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap",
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
        # Section 1.9 leaves "Earned income of a child under the age of 18"
        # empty.
        adult = person("age", period) >= p.earned_income_min_age
        unearned = 0
        for source in p.sources.unearned:
            unearned = unearned + max_(person(source, period), 0)
        personal_income = where(adult, earned, 0) + unearned
        # Section 1.9 ticks TANF and General Assistance benefits, which cover
        # TAFDC and EAEDC. No Massachusetts HEAP source names the state
        # supplement to SSI; it counts as cash assistance under the gross
        # income basis of section 1.8. SPM-unit payments are added once, and
        # the person-level supplement is summed over members.
        assistance = add(spm_unit, period, ["tanf", "ma_eaedc", "ma_state_supplement"])
        return spm_unit.sum(personal_income) + max_(assistance, 0)
