from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    full_benefit_medicaid_enrolled,
)


class part_d_lis_automatic_enrollment(Variable):
    value_type = bool
    entity = Person
    label = "Full-benefit Medicaid or SSI route to Extra Help"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.772",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.773#p-423.773(c)",
    )

    def formula(person, period, parameters):
        medicaid = full_benefit_medicaid_enrolled(person, period)
        ssi = add(person, period, ["ssi"]) > 0
        return medicaid | ssi
