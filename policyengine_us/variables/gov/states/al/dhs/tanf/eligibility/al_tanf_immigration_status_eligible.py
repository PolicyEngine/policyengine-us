from policyengine_us.model_api import *


class al_tanf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Alabama TANF citizenship or immigration requirement"
    reference = (
        "https://uscode.house.gov/us/usc/t8/s1613/",  # (a), (b)(3)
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
            (
                "REFUGEE",
                "ASYLEE",
                "DEPORTATION_WITHHELD",
                "CUBAN_HAITIAN_ENTRANT",
                "COFA_RESIDENT",
            ),
        )
        has_exception = person("al_tanf_five_year_bar_exempt", period)
        is_qualified = person("is_citizen_or_legal_immigrant", year)
        # The annual federal flag predates the midyear COFA expansion in
        # its first year. Use the applicable monthly list for that transition.
        compact = status == status.possible_values.COFA_RESIDENT
        if (
            "COFA_RESIDENT"
            not in parameters(year).gov.dhs.immigration.qualified_noncitizen_status
        ):
            is_qualified = where(
                compact,
                "COFA_RESIDENT"
                in parameters(period).gov.dhs.immigration.qualified_noncitizen_status,
                is_qualified,
            )
        years_in_status = person("al_tanf_years_in_qualified_status", period)
        bar_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        birth_month = person("al_tanf_birth_month", year)
        age = person("age", year) - (
            (birth_month > period.start.month) & (birth_month <= 12)
        )
        served_bar = (years_in_status >= bar_years) & (age >= bar_years)
        return has_exception | (
            is_qualified & (is_citizen | status_is_exempt | served_bar)
        )
