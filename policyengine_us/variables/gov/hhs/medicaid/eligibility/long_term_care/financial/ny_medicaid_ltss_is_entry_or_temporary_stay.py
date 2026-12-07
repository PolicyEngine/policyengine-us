from policyengine_us.model_api import *


class ny_medicaid_ltss_is_entry_or_temporary_stay(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "New York Medicaid LTSS entry/partial month or temporary stay"
    documentation = (
        "Whether a New York institutionalized applicant is in an entry/partial "
        "month or temporary stay (not yet permanent absence status), invoking "
        "18 NYCRR § 360-4.10(b)(3) SSI-related community-style budgeting with "
        "actual incoming community-spouse contributions against the $1,836 "
        "one-person MNIL rather than chronic-care NAMI budgeting."
    )
    reference = ("https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.10",)

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
