from policyengine_us.model_api import *


class hi_ccap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Hawaii CCAP Exhibit II monthly income limit"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=73"

    def formula_2021_08_06(spm_unit, period, parameters):
        exhibit = parameters(period).gov.states.hi.bessd.ccap.exhibit_ii
        size = spm_unit("hi_ccap_family_size", period.this_year)
        limits = np.asarray(exhibit.income_limits)
        row = min_(max_(size, 1), limits.size) - 1
        additional_people = max_(size - limits.size, 0)
        return (
            limits[row] + additional_people * exhibit.additional_person_income_limit
        )
