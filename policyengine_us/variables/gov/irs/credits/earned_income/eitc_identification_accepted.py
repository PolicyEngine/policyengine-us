from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import (
    identification_with_state_eitc_waiver,
)


class eitc_identification_accepted(Variable):
    value_type = bool
    entity = Person
    label = "Person's taxpayer identification number counts for the EITC"
    documentation = (
        "Whether the person meets the EITC identification requirements. The "
        "federal credit requires a Social Security number valid for "
        "employment. A state waiver can accept an ITIN or an SSN regardless "
        "of work authorization. Maine also requires the number to have been "
        "issued by the return due date."
    )
    definition_period = YEAR
    reference = (
        # IRC 32(c)(1)(E), 32(c)(3)(D) and 32(m).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
    )

    def formula(person, period, parameters):
        valid_ssn = person("meets_eitc_identification_requirements", period)
        waived = person.tax_unit("eitc_ssn_limitation_waived", period)
        if not waived.any():
            return valid_ssn
        accepted = identification_with_state_eitc_waiver(person, period, valid_ssn)
        return where(waived, accepted, valid_ssn)
