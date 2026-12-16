from policyengine_us.model_api import *


class ny_mbi_wpd_medically_improved(Variable):
    value_type = bool
    entity = Person
    label = "Former New York MBI-WPD Basic participant medically improved at review with a continuing severe impairment"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        # PDF pages 2-3
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=2",
    )

    def formula(person, period, parameters):
        # A new applicant cannot enter the Medical Improvement group.
        # Report the disability review determination for the months it covers.
        return False
