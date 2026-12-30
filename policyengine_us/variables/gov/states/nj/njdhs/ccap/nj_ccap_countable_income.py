from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class nj_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NJ
    reference = "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=23"

    def formula(spm_unit, period, parameters):
        lowest, highest, stored = annual_income(spm_unit, period, parameters)
        # If an amount can stand for more than one cent, keep the sum as stored.
        annual = where(lowest == highest, lowest / 100, stored)
        return annual / MONTHS_IN_YEAR


def cents_range(amount, times=1):
    # Recover yearly cents from one stored amount at a time. From
    # $131,072, several whole cents can share one 32-bit number. So return the
    # lowest and the highest cent that the stored amount can stand for. A cent
    # exactly halfway to the next stored number counts on both sides.
    stored = amount.astype(np.float32)
    below = np.nextafter(stored, np.float32(-np.inf)).astype(np.float64)
    above = np.nextafter(stored, np.float32(np.inf)).astype(np.float64)
    stored = stored.astype(np.float64)
    in_cents = 100 * times
    # An amount with a fraction of a cent counts as the nearest cent.
    nearest = np.rint(stored * in_cents)
    lowest = np.ceil((stored + below) / 2 * in_cents)
    highest = np.floor((stored + above) / 2 * in_cents)
    return min_(nearest, lowest), max_(nearest, highest)


def entered_income_cents(monthly):
    # Recover the yearly cents behind a monthly amount that someone entered. An
    # amount entered for the year is divided by 12 in 64 bits, and the month is
    # stored in 32 bits. From $8,192 a month, two yearly amounts a cent apart
    # can have the same stored month. Take the lower one. At the start of a
    # bracket it gives the lower rate, as this year's higher guideline does.
    nearest = np.rint(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100)
    lower = (nearest - 1) / 100
    lower_month = (lower / MONTHS_IN_YEAR).astype(np.float32)
    return where(lower_month == monthly, nearest - 1, nearest)


def pension_amounts(person, year):
    # Adding the two parts in float32 can shift the result by a cent.
    # Keep an entered total instead, even if it explicitly says zero.
    simulation = person.simulation
    components = ("taxable_pension_income", "tax_exempt_pension_income")
    if not has_input_for_period(simulation, "pension_income", year):
        return [person(name, year) for name in components]

    total = person("pension_income", year)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get("people", {})
    supplied = []
    for row in rows.values():
        value = row.get("pension_income")
        if isinstance(value, dict):
            value = value.get(str(year), value.get(year.start.year))
        supplied.append(value is not None)
    for group in situation.get("axes") or []:
        for axis in group:
            if axis["name"] == "pension_income" and str(
                axis.get("period", year)
            ) == str(year):
                index = axis.get("index", 0)
                if 0 <= index < len(supplied):
                    supplied[index] = True
    if not any(supplied) or all(supplied) or person.count % len(rows):
        # A direct array supplies all people.
        return [total]
    entered = np.tile(supplied, person.count // len(rows)) | (total != 0)
    return [where(entered, total, 0)] + [
        where(entered, 0, person(name, year)) for name in components
    ]


def annual_income(spm_unit, period, parameters):
    # Return the lowest and the highest sum of yearly cents that the stored
    # amounts can stand for, and the sum of the stored amounts in dollars.
    p = parameters(period).gov.states.nj.njdhs.ccap.income.countable_income
    # N.J.A.C. 10:15 does not enumerate an explicit minor-child earnings
    # exclusion the way VA (8VAC20-790-40(H)) and CT (17b-749-05(b)(2)(E))
    # do, and the PolicyEngine model cannot cite an on-point NJ rule.
    # Apply the same conservative minor-earnings filter Virginia uses
    # (`age >= 18`) to the earned-income sources. This matches VA's
    # explicit exclusion and is strictly narrower than counting all
    # household earnings; it is also consistent with the NJ CC-1
    # application form (03/24) Section D, which does not collect
    # minor children's earnings. Unearned income still counts for
    # all SPM-unit members.
    person = spm_unit.members
    # `age` is YEAR-defined; use period.this_year inside this
    # monthly formula to get the annual value instead of age/12.
    is_adult = person("age", period.this_year) >= 18
    amounts = [
        (person(source, period.this_year) * is_adult, 1) for source in p.earned_sources
    ]
    for source in p.unearned_sources:
        if source == "pension_income":
            amounts.extend(
                (part, 1) for part in pension_amounts(person, period.this_year)
            )
        elif spm_unit.entity.get_variable(source).definition_period == YEAR:
            amounts.append((person(source, period.this_year), 1))
        else:
            amounts.append((person(source, period), MONTHS_IN_YEAR))
    lowest, highest, stored = np.zeros((3, person.count), dtype=np.float64)
    for amount, times in amounts:
        low, high = cents_range(amount, times)
        lowest += low
        highest += high
        stored += amount.astype(np.float64) * times
    return spm_unit.sum(lowest), spm_unit.sum(highest), spm_unit.sum(stored)
