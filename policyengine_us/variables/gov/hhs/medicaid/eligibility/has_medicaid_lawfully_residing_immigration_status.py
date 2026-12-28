from policyengine_us.model_api import *


class has_medicaid_lawfully_residing_immigration_status(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets the immigration requirements of the Medicaid and CHIP lawfully residing option"
    reference = (
        "https://downloads.cms.gov/cmsgov/archived-downloads/smdl/downloads/sho10006.pdf#page=3",
    )

    def formula_2009_04_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.lawfully_residing
        status = person("immigration_status", period)
        listed_status = np.isin(status.decode_to_str(), p.immigration_statuses)
        applicant = status == status.possible_values.ASYLUM_APPLICANT
        authorized = person("has_asylum_application_employment_authorization", period)
        young_applicant = (person("age", period) < p.asylum_application_age_limit) & (
            person("asylum_application_pending_days", period)
            >= p.asylum_application_min_pending_days
        )
        return listed_status | (applicant & (authorized | young_applicant))
