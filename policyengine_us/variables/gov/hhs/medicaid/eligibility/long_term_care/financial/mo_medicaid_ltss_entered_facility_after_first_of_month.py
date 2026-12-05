from policyengine_us.model_api import *


class mo_medicaid_ltss_entered_facility_after_first_of_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Missouri MO HealthNet LTSS mid-month institutional admission flag"
    documentation = (
        "Whether the applicant entered the MO HealthNet certified vendor "
        "facility after the first day of the month of request. Under MO DSS "
        "MHABD Manual § 0815.030.15, vendor surplus is effective the first "
        "day of the following month (zero surplus in the admission month). "
        "Non-carryover monthly boolean input."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-15/",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
