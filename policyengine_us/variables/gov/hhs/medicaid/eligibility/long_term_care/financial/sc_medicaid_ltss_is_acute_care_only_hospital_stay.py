from policyengine_us.model_api import *


class sc_medicaid_ltss_is_acute_care_only_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "South Carolina hospital stay is acute-care-only (not swing-bed LTSS)"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when a South Carolina hospital inpatient "
        "(medicaid_ltss_is_hospital_inpatient=True) is receiving acute-care-"
        "only inpatient hospital services rather than hospital swing-bed "
        "nursing-facility-level LTSS. Defaults to True each month so passing "
        "only medicaid_ltss_is_hospital_inpatient=True models an acute-care-"
        "only stay (disallowing Income Trusts under SC MPPM 304.19.01 and "
        "exempting the home from the 42 USC 1396p(f)(1)(A) LTSS home-equity "
        "bar). Set to False alongside medicaid_ltss_is_hospital_inpatient=True "
        "for hospital swing-bed nursing-facility stays (classified as "
        "nursing-facility services under SC Nursing Facility Services "
        "Provider Manual printed pp. 1 and 13, PDF pp. 4 and 16), which allow Income Trusts "
        "under SC MPPM 304.19.01 and remain subject to the $752,000 federal "
        "home-equity bar under 42 USC 1396p(f)(1)(A)."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396p.htm",
        # SC Nursing Facility Services Provider Manual, PDF pages 4 and 16 (printed pp. 1 and 13).
        "https://provider.scdhhs.gov/internet/pdf/manuals/Nursing/Manual.pdf#page=4",
        "https://provider.scdhhs.gov/internet/pdf/manuals/Nursing/Manual.pdf#page=16",
    )

    def formula(person, period, parameters):
        return True
