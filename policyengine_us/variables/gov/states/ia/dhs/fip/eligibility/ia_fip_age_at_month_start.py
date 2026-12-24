from policyengine_us.model_api import *


class ia_fip_age_at_month_start(Variable):
    value_type = float
    entity = Person
    label = "Age on the first day of the Iowa FIP benefit month"
    definition_period = MONTH
    documentation = "Negative through the month of birth when an exact later birth date is supplied."
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=1"
    )

    def formula(person, period, parameters):
        birth = person("ia_fip_birth_date", period.this_year)
        annual_age = person("age", period.this_year)
        birth_month = birth.astype("datetime64[M]")
        month = np.datetime64(period.start.date, "M")
        # A birthday after the first affects eligibility in the following month.
        effective_month = birth_month + (birth > birth_month).astype(int)
        months = (month - effective_month).astype(int)
        return where(birth == np.datetime64(date.min), annual_age, months // 12)
