from policyengine_us.model_api import *


class sc_medicaid_ltss_is_acute_care_only_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "South Carolina hospital stay is acute-care-only (not swing-bed LTSS)"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a South Carolina hospital inpatient "
        "(medicaid_ltss_is_hospital_inpatient=True) is receiving acute-care-"
        "only inpatient hospital services rather than hospital swing-bed "
        "nursing-facility-level LTSS. Under 42 USC 1396p(f)(1)(A) and "
        "SC DHHS Medicaid Policy and Procedures Manual (Ch. 304), hospital "
        "swing-bed LTSS stays remain subject to the $752,000 home-equity "
        "payment bar, whereas explicitly flagged acute-care-only hospital "
        "stays are exempt. Defaults to False each month."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#f_1"

    def formula(person, period, parameters):
        return False
