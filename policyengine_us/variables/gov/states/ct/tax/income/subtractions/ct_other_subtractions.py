from policyengine_us.model_api import *


class ct_other_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    documentation = (
        "Connecticut other subtractions from federal adjusted gross income reported on "
        "Form CT-1040, Schedule 1, Line 49 (Other subtractions), entered as a positive amount. "
        "Do not include U.S. government interest, Social Security adjustments, "
        "military retirement pay, pension/annuity subtractions, state tax refunds, "
        "CHET contributions, ABLE account contributions, or qualifying funeral "
        "honor guard compensation from 2026, "
        "which PolicyEngine computes separately."
    )
    reference = "https://portal.ct.gov/-/media/drs/forms/2025/income/2025-ct-1040-instructions_1225.pdf#page=10"
