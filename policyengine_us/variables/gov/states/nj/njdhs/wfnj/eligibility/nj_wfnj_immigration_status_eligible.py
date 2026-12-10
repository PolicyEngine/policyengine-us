from policyengine_us.model_api import *


class nj_wfnj_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey WFNJ immigration status eligibility"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=59"  # N.J.A.C. 10:90-2.10

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year).decode_to_str()
        p = parameters(period).gov
        qualified = np.isin(status, p.dhs.immigration.qualified_noncitizen_status)
        subject_to_bar = np.isin(
            status,
            ["LEGAL_PERMANENT_RESIDENT", "PAROLED_ONE_YEAR", "CONDITIONAL_ENTRANT"],
        )
        years = person("nj_wfnj_years_since_us_entry", period)
        past_bar = years >= p.hhs.tanf.five_year_bar_years
        military = person("is_military", year) | person("is_veteran", year)
        return (status == "CITIZEN") | (
            qualified & (~subject_to_bar | past_bar | military)
        )
