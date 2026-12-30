from policyengine_us.model_api import *


class va_medicaid_worker_abd_applicant(Variable):
    entity = Person
    value_type = bool
    label = "Virginia ABD applicant for or recipient of Medicaid"
    definition_period = MONTH
    documentation = (
        "Report aged, blind or disabled applicants for or recipients of any "
        "Medicaid group. A disabled worker meeting the WIN account "
        "requirement is presumed to be applying unless specified otherwise."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=104",
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=67",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        return person("va_medicaid_worker_win_account", period) & (
            person("meets_ssi_disability_criteria", period.this_year)
            | person("is_blind", period.this_year)
            | (person("social_security_disability", period) > 0)
        )
