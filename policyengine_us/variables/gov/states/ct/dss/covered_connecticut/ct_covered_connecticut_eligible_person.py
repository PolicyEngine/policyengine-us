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
        "A member must qualify for the federal premium tax credit and meet "
        "the state's separate Medicaid income test. C.G.S. "
        "19a-754c(b)(1) covers adults from 19 to 64, parents and needy "
        "caretaker relatives, and their tax dependents of 26 or younger, who "
        "'are ineligible for Medicaid because their income exceeds the "
        "Medicaid income limits'. The member's Medicaid category includes "
        "the income test even when immigration status bars coverage or the "
        "Exchange approved advance payments based on an estimate. The "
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
        # The category applies the member's Medicaid income limit before
        # any immigration bar or Exchange determination for the credit.
        outside_medicaid = category == category.possible_values.NONE
        # A credit supplied without Medicaid income looks like zero income.
        # Keep that result unless an estimate or a status bar explains why
        # the member can get the credit within the Medicaid limit.
        income = person("medicaid_household_income", period)
        income_cents = np.rint(income.astype(np.float64) * 100)
        income_unclear = (
            (income_cents == 0)
            & person("is_medicaid_immigration_status_eligible", period)
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
        return (
            has_credit
            & (adult | caretaker | dependent)
            & (outside_medicaid | income_unclear)
        )
