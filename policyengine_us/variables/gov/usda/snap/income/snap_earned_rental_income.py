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
        rent_entered = period in person.get_holder("rental_income").get_input_periods(
            person.simulation.branch_name
        )
        rent = max_(person("rental_income", period), 0)
        name = "managed_rental_income"
        years = person.get_holder(name).get_input_periods(person.simulation.branch_name)
        entered = np.zeros(person.count, dtype=bool)
        current_entered = np.zeros(person.count, dtype=bool)
        latest = np.zeros(person.count)
        full = np.zeros(person.count, dtype=bool)
        for year in sorted(years, reverse=True):
            if year.start > period.start:
                continue
            values = entered_values(person, name, year)
            if values is None:
                # In an array, -1 always means no answer. Check before uprating.
                entered = person(name, year) != -1
                latest = person(name, period)
                full = (year != period) & (latest < 0)
                break
            reported = np.array([value is not None for value in values])
            stored = person(name, year)
            if year == period:
                # Only a person's own record can identify a loss of exactly $1.
                current_entered = reported | (stored != -1)
                entered = current_entered.copy()
            else:
                # Use the most recent answer for each person. A different
                # household's current entry can replace carried rent with -1.
                answered = reported | (stored != -1)
                prior = answered & ~entered
                if prior.any():
                    latest = where(prior, stored, latest)
                    rents = entered_values(person, "rental_income", year)
                    # With no earlier total, compare with this year's rent.
                    has_rent = np.array([value is not None for value in rents])
                    total = where(has_rent, person("rental_income", year), rent)
                    if not rent_entered:
                        # Project the same managed share as the recorded year.
                        project = prior & has_rent & (total > 0)
                        latest[project] = (
                            stored[project].astype(np.float64)
                            * rent[project]
                            / total[project]
                        )
                    else:
                        # Keep at least the recorded profit when rent falls.
                        grow = prior & (stored > 0) & has_rent & (total > 0)
                        profit = stored[grow].astype(np.float64)
                        latest[grow] = max_(profit, profit * rent[grow] / total[grow])
                    cents = np.rint(stored.astype(np.float64) * 100)
                    rent_cents = np.rint(total.astype(np.float64) * 100)
                    full |= prior & (cents > 0) & (cents >= rent_cents)
                    # A recorded loss defaults to all rent. Zero carries forward.
                    full |= prior & (cents < 0)
                entered |= answered
            if entered.all():
                break
        managed = person(name, period)
        managed = where(~current_entered & entered & ~full, latest, managed)
        amount = where(entered & ~full, clip(managed, 0, rent), rent)
        return where(hours >= threshold, amount, 0)
