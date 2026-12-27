from policyengine_us.model_api import *


class ar_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Arkansas LIHEAP summer regular cooling assistance"
    defined_for = StateCode.AR
    reference = (
        # FFY2027 plan item 3.3 includes direct bills and utilities in rent.
        "https://liheapch.acf.gov/docs/2027/state-plans/AR_Plan_2027.pdf#page=13",
        # FY2026 state plan sections 3.1-3.3: the heating income chart and an
        # energy burden; no asset test.
        # PDF pages 12-13
        "https://liheapch.acf.gov/docs/2026/state-plans/AR_Plan_2026.pdf#page=12",
        # FFY 2025 manual section 2.1: "Only electric benefits are available
        # during the Summer Program." Section 4.8.1: the energy burden of a
        # household that receives a utility bill.
        # PDF pages 29, 63
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=29",
        # FFY 2026 manual sections 2.1, 4.7 and 4.8.
        # PDF pages 20, 48, 54-55
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("ar_liheap_household_size", period)
        income = spm_unit("ar_liheap_countable_income", period)
        income_limit = spm_unit("ar_liheap_income_limit", period)
        # The summer program pays only electric benefits (manual 2.1).
        # A bill also needs a reported cooling cost in two kinds of homes that
        # the model cannot settle (issue 13306): subsidized housing, where an
        # allowance may cover the bill, and homes where countable income leaves
        # out the earnings of a high school student aged 18. Section 4.7 counts
        # those earnings when the student works full time or is emancipated and
        # applies as the head of household.
        p = parameters(period).gov.states.ar.ee.aeo.liheap.income
        person = spm_unit.members
        age = person("age", period)
        in_high_school = person("is_in_secondary_school", period) | person(
            "is_in_k12_school", period
        )
        earned_income = 0
        for source in p.sources.earned:
            earned_income = earned_income + max_(person(source, period), 0)
        student_earnings_left_out = spm_unit.any(
            in_high_school
            & (age >= p.earned_minimum_age)
            & (age <= p.high_school_student_age_limit)
            & (earned_income > 0)
        )
        subsidized = spm_unit.household("is_in_public_housing", period) | spm_unit(
            "receives_housing_assistance", period
        )
        needs_report = subsidized | student_earnings_left_out
        pays_electric_bill = (
            spm_unit("pre_subsidy_electricity_expense", period) > 0
        ) & (~needs_report | spm_unit("has_cooling_expense", period))
        # Item 3.3 also covers indirect payment through unsubsidized rent.
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        responsible = pays_electric_bill | (utilities_in_rent & ~subsidized)
        return (size > 0) & (income <= income_limit) & responsible
