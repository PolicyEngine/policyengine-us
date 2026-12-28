from policyengine_us.model_api import *


def _own_entry(person, name, period, blank):
    """Return each person's value for the month, and who has an entry of their own.

    Core repeats an entry in later months, but leaves them blank once anybody else
    in the simulation has an entry there. Neither is an entry of the person's own.
    """
    value = person(name, period)
    entered = has_input_for_period(person.simulation, name, period)
    return value, entered & (value > blank)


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
        # Take each person's last due date and last month of pregnancy within twelve
        # months, so that an entry for January counts for the whole year. Count the
        # months since that month of pregnancy.
        blank = np.datetime64(date.min)
        due_date, last_entry, months_since, had_entry = blank, 0, 0, False
        for months_ago in reversed(range(MONTHS_IN_YEAR)):
            earlier = period.offset(-months_ago, MONTH)
            value, has_entry = _own_entry(
                person, "me_tanf_expected_delivery_date", earlier, blank
            )
            due_date = where(has_entry, value, due_date)
            value, has_entry = _own_entry(person, "current_pregnancy_month", earlier, 0)
            is_new = has_entry & ~(had_entry & (value == last_entry))
            last_entry = where(is_new, value, last_entry)
            months_since = where(is_new, 0, months_since + 1)
            had_entry = has_entry
        reported_receipt = person.spm_unit("me_tanf_benefit_receipt_date", period)
        first_day = np.datetime64(period.start.date)
        last_day = np.datetime64(period.stop.date)
        # An entry carries over to later months, but counts only in its own.
        in_month = (reported_receipt >= first_day) & (reported_receipt <= last_day)
        receipt_date = where(in_month, reported_receipt, first_day)
        days_until_due = (due_date - receipt_date).astype(int)
        due_soon = (days_until_due >= 0) & (days_until_due <= p.pregnancy_due_date_days)
        # Without a due date, the month of pregnancy stands for the 90 days. An
        # entry for this month counts as it is. Two calendar months can hold the same
        # month of pregnancy, but a third one shows an entry for the whole year. That
        # one and a month without an entry go on from the last entry, and only
        # through the ninth month, when the birth is expected.
        counts_as_entered = has_entry & (months_since <= 1)
        month = where(counts_as_entered, value, last_entry + months_since)
        last_month = where(
            counts_as_entered, p.pregnancy_month.max, p.pregnancy_month.max - 1
        )
        late_month = (month >= p.pregnancy_month.min) & (month <= last_month)
        no_due_date = due_date == blank
        return is_pregnant & where(no_due_date, late_month, due_soon)
