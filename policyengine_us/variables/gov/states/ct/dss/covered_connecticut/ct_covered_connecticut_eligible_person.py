from policyengine_us.model_api import *


class ct_covered_connecticut_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Member qualifies for the Covered Connecticut Program"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        # C.G.S. 19a-754c(b)(1)(A), (C) and (D), 2023 revision.
        "https://www.cga.ct.gov/2023/pub/chap_368dd.htm#sec_19a-754c",
        # PDF pages 706-707: Public Act 26-68, Sec. 462.
        "https://www.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00068-R00SB-00001-PA.PDF#page=706",
        "https://portal.ct.gov/dss/health-and-home-care/covered-connecticut-program",
    )
    documentation = (
        "Whether a member meets the Covered Connecticut Program's rules other "
        "than household income: the federal premium tax credit, an age or "
        "family group, and a reason for being outside Medicaid. C.G.S. "
        "19a-754c(b)(1) covers adults from 19 to 64, parents and needy "
        "caretaker relatives, and their tax dependents of 26 or younger, who "
        "'are ineligible for Medicaid because their income exceeds the "
        "Medicaid income limits'. Someone in a Medicaid category whom only "
        "immigration status keeps out of Medicaid doesn't qualify. The "
        "coverage of a disabled child over 26 who depends on a parent adds "
        "nobody here, because the adult ages already include that child up "
        "to 64."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dss.covered_connecticut
        has_credit = person("is_aca_ptc_eligible", period)
        # "not more than sixty-four years of age" lasts until the 65th birthday.
        age = np.floor(person("age", period))
        adult = (age >= p.min_age) & (age <= p.max_age)
        caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        dependent = person("is_tax_unit_dependent", period) & (
            age <= p.dependent_max_age
        )
        category = person("medicaid_category", period)
        in_medicaid_category = category != category.possible_values.NONE
        status_bars_medicaid = in_medicaid_category & ~person(
            "is_medicaid_immigration_status_eligible", period
        )
        return has_credit & (adult | caretaker | dependent) & ~status_bars_medicaid
