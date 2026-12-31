from policyengine_us.model_api import *


def _possible_entry(person, name, period, blank):
    """Return each person's value for the month, and whether it can be an entry.

    Once anybody in the simulation has an entry for a month, core fills that month
    for everybody else too, with their own last entry of the same year or with the
    default. So a value that repeats the last one may be carried over.
    """
    value = person(name, period)
    entered = has_input_for_period(person.simulation, name, period)
    return value, entered & (value > blank)


def _reported_zero(person, period):
    """With only monthly inputs, Core can fill other people's rows with zero."""
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows or person.count % len(rows):
        # Without individual records only a sole person's zero is unambiguous.
        return person.count == 1
    reported = []
    for row in rows.values():
        months = row.get("current_pregnancy_month")
        reported.append(
            isinstance(months, dict) and months.get(str(period)) is not None
        )
    # Each point on a simulation axis repeats the original people in order.
    return np.tile(reported, person.count // len(rows))


class me_tanf_pregnancy_due_date_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maine TANF pregnancy due-date requirement"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula_1997_06_12(person, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        is_pregnant = person("is_pregnant", period.this_year)
        # Take each person's last due date and last month of pregnancy since January
        # of last year, so that an entry for one month counts for the later ones.
        blank = np.datetime64(date.min)
        due_date, last_date, last_entry, months_since = blank, blank, 0, 0
        for months_ago in reversed(range(MONTHS_IN_YEAR + period.start.month)):
            earlier = period.offset(-months_ago, MONTH)
            value, has_entry = _possible_entry(
                person, "me_tanf_expected_delivery_date", earlier, blank
            )
            new_due_date = has_entry & (value != last_date)
            last_date = where(has_entry, value, last_date)
            due_date = where(new_due_date, value, due_date)
            # The same month of pregnancy again in the same year may be carried over,
            # so it doesn't count as another entry, whoever else is in the simulation.
            name = "current_pregnancy_month"
            value, has_entry = _possible_entry(person, name, earlier, 0)
            same_year = months_since < earlier.start.month - 1
            # A January default cannot end a pregnancy reported last year.
            own_zero = (
                has_input_for_period(person.simulation, name, earlier)
                & (value == 0)
                & (last_entry > 0)
                & same_year
            )
            if np.any(own_zero):
                own_zero = own_zero & _reported_zero(person, earlier)
                # A yearly date beyond the ended pregnancy's last possible
                # month belongs to a later pregnancy. Count from the last
                # entry through this zero, then forward to the due month.
                months_ahead = due_date.astype("datetime64[M]") - np.datetime64(
                    earlier.start.date, "M"
                )
                due_month = last_entry + months_since + 1 + months_ahead.astype(int)
                could_be_ended = due_month <= p.pregnancy_month.max
                due_date = where(
                    own_zero & ~new_due_date & could_be_ended, blank, due_date
                )
            is_new = has_entry & ~(same_year & (value == last_entry))
            last_entry = where(own_zero, 0, where(is_new, value, last_entry))
            months_since = where(is_new, 0, months_since + 1)
        reported_receipt = person.spm_unit("me_tanf_benefit_receipt_date", period)
        first_day = np.datetime64(period.start.date)
        last_day = np.datetime64(period.stop.date)
        # An entry carries over to later months, but counts only in its own.
        in_month = (reported_receipt >= first_day) & (reported_receipt <= last_day)
        receipt_date = where(in_month, reported_receipt, first_day)
        days_until_due = (due_date - receipt_date).astype(int)
        due_soon = (days_until_due >= 0) & (days_until_due <= p.pregnancy_due_date_days)
        # Without a due date, the month of pregnancy stands for the 90 days. It goes
        # on from the last entry, but stays below a higher entry for the next month:
        # 6, 6 and 7 can stand on the first of February, March and April.
        month = last_entry + months_since
        next_month = person("current_pregnancy_month", period.offset(1, MONTH))
        entry_follows = (last_entry > 0) & (next_month > last_entry)
        month = where(entry_follows, min_(month, next_month - 1), month)
        # The birth is expected after the ninth month, so the tenth counts only in the
        # month of its entry.
        last_month = p.pregnancy_month.max - (months_since > 0)
        late_month = (month >= p.pregnancy_month.min) & (month <= last_month)
        no_due_date = due_date == blank
        by_month = (last_entry > 0) & late_month
        return is_pregnant & where(no_due_date, by_month, due_soon)
