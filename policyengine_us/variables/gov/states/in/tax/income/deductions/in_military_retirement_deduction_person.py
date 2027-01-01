from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class in_military_retirement_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Indiana military retirement deduction per person"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://forms.in.gov/Download.aspx?id=12512#page=17",
        # PDF pages 16-17
        "https://forms.in.gov/Download.aspx?id=12997#page=16",
        "https://forms.in.gov/Download.aspx?id=13952#page=21",
        "https://www.in.gov/dor/files/legislative-synopsis-2019.pdf#page=68",
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-2-4",
        # 2025 IT-40 booklet, deduction 632
        "https://forms.in.gov/Download.aspx?id=16915#page=22",
        # 2026 IT-40 booklet, deduction 632
        "https://forms.in.gov/Download.aspx?id=17336#page=21",
        "https://www.in.gov/dor/files/ib27.pdf",
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.deductions.military_retirement
        )
        # Dependents' income is not in federal AGI; they report it on their
        # own return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # IC 6-3-2-4(a)(2) covers the service member and surviving spouse.
        retirement_pay = person("military_retirement_pay", period)
        survivor_pay = person("military_retirement_pay_survivors", period)
        if not p.uniformed_services_eligible:
            # A direct entry fills omitted rows with zero. Use only the
            # recipient's entry, including an explicitly reported zero.
            retirement_pay = where(
                reported(person, "armed_forces_retirement_pay", period),
                person("armed_forces_retirement_pay", period),
                retirement_pay
                * person("military_retirement_pay_is_armed_forces", period),
            )
            survivor_pay = where(
                reported(person, "armed_forces_retirement_pay_survivors", period),
                person("armed_forces_retirement_pay_survivors", period),
                survivor_pay
                * person("military_retirement_pay_survivors_is_armed_forces", period),
            )

        surviving_spouse = person("is_surviving_spouse", period)
        military_retirement = retirement_pay + survivor_pay * surviving_spouse
        # Schedule 2, line 7 gives service pay first use of each filer's cap.
        if p.shared_cap_min_age:
            cap = (
                parameters(period)
                .gov.states["in"]
                .tax.income.deductions.military_service.max
            )
            service = person("military_service_income", period)
            remaining = max_(0, cap - max_(0, service))
            eligible = head_or_spouse & (person("age", period) >= p.shared_cap_min_age)
            return min_(military_retirement, remaining) * eligible
        excess = max_(0, military_retirement - p.base)
        person_deduction = min_(military_retirement, p.base) + p.excess_rate * excess
        if p.shares_service_limit:
            # Service pay, retired pay and survivor's benefits have one limit
            # for each person, and service pay uses it first.
            service_limit = (
                parameters(period)
                .gov.states["in"]
                .tax.income.deductions.military_service.max
            )
            service_pay = max_(person("military_service_income", period), 0)
            remaining = max_(service_limit - service_pay, 0)
            # An entered birth year gives the age on December 31. Core stores
            # zero for people without one if anyone else enters theirs.
            birth_year = person("birth_year", period)
            entered = (birth_year != 0) & reported(person, "birth_year", period)
            age = where(entered, period.start.year - birth_year, person("age", period))
            # Fill only missing ages, newest reported birth year first.
            missing = ~(entered | reported(person, "age", period))
            years = person.get_holder("birth_year").get_known_periods()
            for prior in sorted(years, reverse=True):
                if prior.start.year >= period.start.year:
                    continue
                use = missing & reported(person, "birth_year", prior)
                if np.any(use):
                    birth = person("birth_year", prior)
                    use &= birth != 0
                    age = where(use, period.start.year - birth, age)
                    missing &= ~use
            old_enough = age >= p.minimum_age
            person_deduction = min_(person_deduction, remaining) * old_enough
        return person_deduction * head_or_spouse
