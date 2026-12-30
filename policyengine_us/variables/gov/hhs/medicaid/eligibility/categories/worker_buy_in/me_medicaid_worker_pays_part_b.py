from policyengine_us.model_api import *


class me_medicaid_worker_pays_part_b(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "MaineCare worker responsible for the Medicare Part B premium"
    documentation = (
        "Report responsibility for the specific month when Part B liability "
        "changes during the year. A full year's out-of-pocket premium "
        "establishes the default. A partial payment alone does not identify "
        "the months of responsibility."
    )
    reference = "https://regulations.justia.com/states/maine/10/144/chapter-332/part-7/section-144-332-7-6/"

    def formula(person, period, parameters):
        year = period.this_year
        enrolled = person("medicare_part_b_enrolled", year)
        if not enrolled.any():
            return False
        paid = person("medicare_part_b_premium", year)
        standard = (
            parameters(year).gov.hhs.medicare.part_b.base_premium * MONTHS_IN_YEAR
        )
        gross = max_(person("gross_medicare_part_b_premium", year), standard)
        return enrolled & (np.round(paid, 2) >= np.round(gross, 2))
