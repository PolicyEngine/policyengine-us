from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_unit_is_unsettled import (
    is_unsettled,
)


class de_tanf_earned_income_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of the Delaware TANF earned income disregard"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    documentation = (
        "In months 1 to 4 the flat and percentage disregards apply. In months 5 "
        "to 12 only the flat one does, and from month 13 neither does. Enter the "
        "month from the case record for a single month. It then advances by one "
        "each month until December, so enter it again for the next year. A value "
        "entered for a whole year doesn't advance. Zero means that no month was "
        "entered, and both disregards apply. The disregards return after 12 "
        "months without TANF, so enter 1 then. When one household enters a "
        "month, others in the same run read zero for that month. A month with "
        "earnings of $90 or less doesn't count as one of the first 4 months, and "
        "the 4 months start again. That needs entries that settle who is in the "
        "assistance unit (see de_tanf_unit_is_unsettled). A month without "
        "earnings doesn't start them again, because earnings that one household "
        "enters for a month read as zero for the others. After a month without "
        "work, enter 1 for the next month with earnings. Do the same if TANF "
        "ended before the fourth month and returns."
    )

    def formula(person, period, parameters):
        if period.start.month == 1:
            return 0
        last_month = period.offset(-1, MONTH)
        previous = person("de_tanf_earned_income_disregard_month", last_month)
        # Before the first modeled grant, keep advancing the entered month
        # without looking up earnings before the child age limits begin.
        if period.start < (2011, 10, 1):
            return where(previous > 0, previous + 1, 0)
        # DSSM 4004.2: "When an earner's wages are so low ($90 or less in the
        # month)", that month does not count as one of the four, and the earner
        # is eligible for four additional months.
        p = parameters(last_month).gov.states.de.dhss.tanf.income.deductions
        earnings = person("de_tanf_gross_earned_income", last_month)
        # Zero can also mean that another household entered its earnings for that
        # month. Round the gap, because amounts are stored in single precision.
        low_earnings = (earnings > 0) & (np.round(earnings - p.work_expense, 3) <= 0)
        first_phase = previous <= p.earned_income_disregard.percentage_months
        # When a place in the unit is open, the new months could raise the grant
        # above the manual's amount.
        unsettled = is_unsettled(person, period, parameters)
        counted = where(low_earnings & first_phase & ~unsettled, 0, previous)
        return where(previous > 0, counted + 1, 0)
