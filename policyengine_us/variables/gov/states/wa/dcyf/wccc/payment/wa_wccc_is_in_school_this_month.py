from policyengine_us.model_api import *


class wa_wccc_is_in_school_this_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Washington WCCC school attendance this month"
    documentation = (
        "Includes kindergarten and qualifying home-based instruction. "
        "Supply monthly enrollment for changes during the year. Otherwise "
        "use reported annual attendance or estimate enrollment from age six."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003"

    def formula(person, period, parameters):
        if has_input_for_period(
            person.simulation, "is_in_k12_school", period.this_year
        ):
            return person("is_in_k12_school", period.this_year)
        # Keep the prior age-six estimate where enrollment is unknown.
        # The national K-12 imputation assumes all five-year-olds attend.
        return person("age_in_month", period) >= 6
