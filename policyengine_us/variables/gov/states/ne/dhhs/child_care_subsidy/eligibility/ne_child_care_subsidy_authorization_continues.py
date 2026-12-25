from policyengine_us.model_api import *


class ne_child_care_subsidy_authorization_continues(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska Child Care Subsidy authorization continues for this child"
    definition_period = MONTH
    documentation = (
        "Enter the child's monthly authorization status for the age-13 extension. "
        "By default, enrollment carries the child only until the family's first "
        "redetermination in the calendar year."
    )
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=9",
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=16",
    )
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        # 392 NAC 2-004(E) extends coverage only through the current period.
        months = period.this_year.get_subperiods(MONTH)[: period.start.month]
        redetermined = np.any(
            [
                person.spm_unit("ne_child_care_subsidy_at_redetermination", month)
                for month in months
            ],
            axis=0,
        )
        return person.spm_unit("ne_child_care_subsidy_enrolled", period) & ~redetermined
