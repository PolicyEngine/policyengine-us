from policyengine_us.model_api import *


class ar_tea_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arkansas TEA citizenship or immigration status requirement"
    documentation = (
        "A citizen, or a qualified noncitizen who has held that status for five "
        "years or is exempt from the wait. The exemptions are the ones that the "
        "model's federal Medicaid test uses: refugees and similar statuses, and "
        "people with a military connection. Residents under a Compact of Free "
        "Association and trafficking victims don't wait either (8 U.S.C. "
        "1613(b)(3); 22 U.S.C. 7105(b)(1)). "
        "Arkansas also names permanent residents with 40 qualifying quarters, "
        "but 8 U.S.C. 1613 does not exempt them, so they wait. "
        "years_since_us_entry counts the years, and the wait is over when it "
        "isn't entered."
    )
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-407(a)(4).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=67",
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://uscode.house.gov/us/usc/t22/s7105/",
    )

    def formula(person, period, parameters):
        wait_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        p = parameters(period).gov.hhs.medicaid.eligibility
        status = person("immigration_status", period)
        statuses = status.possible_values
        citizen = status == statuses.CITIZEN
        no_wait = (
            np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
            | (status == statuses.COFA_RESIDENT)
            | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
            | person("is_snap_alien_military_connected", period)
            | (person("years_since_us_entry", period) >= wait_years)
        )
        return person("is_citizen_or_legal_immigrant", period) & (citizen | no_wait)
