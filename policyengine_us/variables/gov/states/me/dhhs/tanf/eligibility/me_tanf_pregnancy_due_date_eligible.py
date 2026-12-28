from policyengine_us.model_api import *


class me_tanf_pregnancy_due_date_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maine TANF pregnancy due-date requirement"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula_1997_06_12(person, period, parameters):
        is_pregnant = person("is_pregnant", period.this_year)
        due_date = person("me_tanf_expected_delivery_date", period)
        reported_receipt = person.spm_unit("me_tanf_benefit_receipt_date", period)
        first_day = np.datetime64(period.start.date)
        last_day = np.datetime64(period.stop.date)
        # An entry carries over to later months, but counts only in its own.
        in_month = (reported_receipt >= first_day) & (reported_receipt <= last_day)
        receipt_date = where(in_month, reported_receipt, first_day)
        p = parameters(period).gov.states.me.dhhs.tanf
        days_until_due = (due_date - receipt_date).astype(int)
        due_soon = (days_until_due >= 0) & (days_until_due <= p.pregnancy_due_date_days)
        # Without a due date, the month of pregnancy stands for the 90 days.
        month = person("current_pregnancy_month", period)
        late_month = (month >= p.pregnancy_month.min) & (month <= p.pregnancy_month.max)
        no_due_date = due_date == np.datetime64(date.min)
        return is_pregnant & where(no_due_date, late_month, due_soon)
