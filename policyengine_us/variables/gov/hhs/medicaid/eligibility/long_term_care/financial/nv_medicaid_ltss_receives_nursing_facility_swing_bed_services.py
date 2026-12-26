from policyengine_us.model_api import *


class nv_medicaid_ltss_receives_nursing_facility_swing_bed_services(Variable):
    value_type = bool
    entity = Person
    label = "Nevada hospital inpatient receives nursing-facility swing-bed services"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a Nevada hospital inpatient also "
        "receives certified nursing-facility swing-bed services during the "
        "calendar month (e.g., acute inpatient care for part of the month "
        "followed by certified NF swing-bed care). Under 42 U.S.C. "
        "§ 1396p(f)(1)(A) and Approved Nevada SPA NV-24-0014 (p. 10), "
        "nursing-facility services—including hospital swing-bed NF care—are "
        "subject to the $752,000 substantial home-equity bar, whereas "
        "acute-care-only hospital stays remain exempt. A monthly formula "
        "resets this input to False in unspecified months."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/NV-24-0014.pdf#page=10",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396p.htm",
    )

    def formula(person, period, parameters):
        return False
