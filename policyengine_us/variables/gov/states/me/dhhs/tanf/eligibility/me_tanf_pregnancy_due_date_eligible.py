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
        receipt_date = where(
            reported_receipt == np.datetime64(date.min),
            np.datetime64(period.start.date),
            reported_receipt,
        )
        max_days = parameters(period).gov.states.me.dhhs.tanf.pregnancy_due_date_days
        days_until_due = (due_date - receipt_date).astype(int)
        return is_pregnant & (days_until_due >= 0) & (days_until_due <= max_days)
