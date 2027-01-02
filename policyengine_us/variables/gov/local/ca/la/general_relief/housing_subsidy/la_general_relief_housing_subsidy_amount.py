from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    SCHEDULE_START,
)


class la_general_relief_housing_subsidy_amount(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Los Angeles County General Relief county housing allowance"
    definition_period = MONTH
    defined_for = "la_general_relief_housing_subsidy_eligible"
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/homelessness/housing-subsidy-management-program.html#custom-title-f75ca3f760",
        "https://dpss.lacounty.gov/content/dam/dpss/documents/en/gr/gr-housing-subsidy/PA%206182%20%28English%29%20ADA%20APPROVED.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # DPSS 46-103 and PA 6182 use the GR 44-203 participant count.
        married = (
            spm_unit("la_general_relief_spouse_case", period)
            if period.start.date >= SCHEDULE_START
            else add(spm_unit, period, ["is_married"])
        )
        p = parameters(period).gov.local.ca.la.general_relief.housing_subsidy
        subsidy_amount = where(married, p.amount.married, p.amount.single)
        rent = add(spm_unit, period, ["rent"])
        # This county allowance excludes the GR contribution and is zero
        # without rent. The landlord payment adds the contribution before
        # its final rent cap; housing_subsidy_paid reports actual county aid.
        return min_(rent, subsidy_amount)
