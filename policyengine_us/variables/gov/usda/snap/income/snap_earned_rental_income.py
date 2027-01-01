from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values


class snap_earned_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rental income treated as SNAP earnings"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=28",
    )

    def formula_2009_01_01(person, period, parameters):
        threshold = parameters(period).gov.usda.snap.income.rental_management_hours
        hours = person("rental_management_hours_per_week", period)
        rent = max_(person("rental_income", period), 0)
        name = "managed_rental_income"
        years = person.get_holder(name).get_input_periods(person.simulation.branch_name)
        entered = np.zeros(person.count, dtype=bool)
        for year in sorted(years, reverse=True):
            if year.start > period.start:
                continue
            values = entered_values(person, name, year)
            if values is None:
                # Legacy flat arrays use -1 for a carried blank. Check the
                # original array, before uprating, only when records are absent.
                entered = (year == period) | (person(name, year) != -1)
                break
            entered |= np.array([value is not None for value in values])
        managed = person(name, period)
        amount = where(entered, clip(managed, 0, rent), rent)
        return where(hours >= threshold, amount, 0)
