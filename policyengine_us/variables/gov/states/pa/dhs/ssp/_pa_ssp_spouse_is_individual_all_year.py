from policyengine_us.model_api import *


def pa_ssp_spouse_is_individual_all_year(person, period):
    """Whether a spouse counts as an individual in every month of the year.

    Medicaid's couple tests stay for the months before a care home splits the
    couple, so they apply unless this is true.
    """
    return np.logical_and.reduce(
        [
            person("pa_ssp_spouse_is_individual", month)
            for month in period.get_subperiods(MONTH)
        ]
    )
