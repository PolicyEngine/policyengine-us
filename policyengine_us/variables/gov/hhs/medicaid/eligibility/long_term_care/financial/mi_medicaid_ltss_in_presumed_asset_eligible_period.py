from policyengine_us.model_api import *


class mi_medicaid_ltss_in_presumed_asset_eligible_period(Variable):
    value_type = bool
    entity = Person
    label = (
        "Michigan Medicaid LTSS applicant is in 12-month presumed asset eligible period"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True during Michigan's 12-month presumed asset eligible period under "
        "MDHHS BEM 402 (pp. 2, 4-5), which begins the calendar month "
        "following the processing month after initial asset eligibility (or "
        "under the BEM 402 p. 2 Special Exception Policy for existing "
        "SSI-related Medicaid recipients) and ends early if the continuous "
        "period of care ends, the community spouse enters LTC/hospital/waiver/"
        "PACE, or the spouse dies or the couple divorces. While True during a "
        "continuing determination with a community spouse, the applicant is "
        "presumed asset-eligible without retesting current assets; once False "
        "after the presumed period ends, BEM 402 p. 5 tests only the "
        "applicant's own countable assets under BEM 400 ($9,950 limit in 2026). A "
        "monthly formula resets this flag to False in unspecified months."
    )
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/402.pdf#page=5"
    )

    def formula(person, period, parameters):
        return False
