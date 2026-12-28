from policyengine_us.model_api import *


class mn_ccap_has_started_kindergarten(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota CCAP child has started kindergarten"
    documentation = (
        "Whole ages assume kindergarten from age five. For a five-year-old "
        "who has not started, enter false for that month or supply a fractional "
        "January age to apply the September entry rule. If the child starts before "
        "the September after their fifth birthday, enter true for each month "
        "starting with the month kindergarten begins."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=327"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap
        age = person("age", period.this_year)
        # Use age at the start of the year. A fractional age can place
        # the fifth birthday before the preceding September. The Monday
        # on or after September 1 always falls in the same payment month.
        entry_month = p.rate_unit.kindergarten_month
        entry_age = p.age_group.center_months.thresholds[-1] / MONTHS_IN_YEAR
        months_since_entry = (period.start.month - entry_month) % MONTHS_IN_YEAR
        age_at_entry = (
            age + (period.start.month - 1 - months_since_entry) / MONTHS_IN_YEAR
        )
        return where(age == np.floor(age), age >= entry_age, age_at_entry >= entry_age)
