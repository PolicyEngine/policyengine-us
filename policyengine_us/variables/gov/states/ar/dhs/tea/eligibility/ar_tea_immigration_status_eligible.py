from policyengine_us.model_api import *


class ar_tea_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arkansas TEA citizenship or immigration status requirement"
    documentation = (
        "A citizen, or a qualified noncitizen who has held that status for five "
        "years or is exempt from the wait. The exemptions are the federal ones: "
        "refugees and similar statuses, and people with a military connection. "
        "years_since_us_entry counts the years, and the wait is over when it "
        "isn't entered."
    )
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-407(a)(4).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf",
        "https://uscode.house.gov/us/usc/t8/s1613/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf
        status = person("immigration_status", period)
        citizen = status == status.possible_values.CITIZEN
        no_wait = (
            np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
            | person("is_snap_alien_military_connected", period)
            | (person("years_since_us_entry", period) >= p.five_year_bar_years)
        )
        return person("is_citizen_or_legal_immigrant", period) & (citizen | no_wait)
