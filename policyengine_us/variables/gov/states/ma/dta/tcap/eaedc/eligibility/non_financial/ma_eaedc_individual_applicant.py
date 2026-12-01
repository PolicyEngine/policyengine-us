from policyengine_us.model_api import *


def individual_applicants(person, period):
    caregiver = person("ma_eaedc_caregiver_applicant", period)
    elderly = person("ma_eaedc_elderly_applicant", period)
    return where(person.spm_unit.any(caregiver), caregiver, elderly)


class ma_eaedc_individual_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Designated Massachusetts EAEDC caregiver or elderly applicant with eligible immigration status"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=53"

    def formula(person, period, parameters):
        status = person("immigration_status", period.this_year)
        return individual_applicants(person, period) & (
            status != status.possible_values.UNDOCUMENTED
        )
