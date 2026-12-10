from policyengine_us.model_api import *


class al_tanf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Alabama TANF citizenship or immigration requirement"
    documentation = (
        "Enter years in qualified status using years_since_us_entry. Its "
        "default treats people with unknown duration as past the bar. Enter "
        "al_tanf_five_year_bar_exempt for a verified additional exception."
    )
    reference = (
        # Rule 660-2-2-.17, PDF pages 14–15.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=14",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=15",
        # Pub. L. 105-33 sec. 5302(c)(1), 111 Stat. 599.
        "https://www.govinfo.gov/content/pkg/PLAW-105publ33/pdf/PLAW-105publ33.pdf#page=349",
    )

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year)
        is_citizen = status == status.possible_values.CITIZEN
        status_is_exempt = np.isin(
            status.decode_to_str(),
            ("REFUGEE", "ASYLEE", "DEPORTATION_WITHHELD", "CUBAN_HAITIAN_ENTRANT"),
        )
        has_exception = person("al_tanf_five_year_bar_exempt", period)
        is_qualified = person("is_citizen_or_legal_immigrant", year)
        years_in_status = person("years_since_us_entry", year)
        bar_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        return is_citizen | (
            is_qualified
            & (status_is_exempt | has_exception | (years_in_status >= bar_years))
        )
