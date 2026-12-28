from policyengine_us.model_api import *


class sd_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Dakota TANF"
    definition_period = MONTH
    documentation = (
        "South Dakota requires a dependent child. The model checks age and "
        "full-time secondary enrollment, but does not test for lack of parental "
        "support or parental unemployment. "
        "The model assumes full-time school attendance for ages 5 through 17. "
        "For an 18-year-old in a program requiring full-time secondary school, "
        "enter both is_in_secondary_school and is_full_time_student. Enter "
        "is_full_time_student for each person because once supplied for anyone, "
        "it defaults to false for everyone without an entry."
    )
    reference = (
        "https://sdlegislature.gov/api/Statutes/28-7A-2.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
        # PDF pages 4-5
        "https://dss.sd.gov/docs/economicassistance/tanf/TANFStatePlan.pdf#page=4",
    )
    defined_for = StateCode.SD

    def formula_1997_09_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.tanf.eligibility.age_limit
        year = period.this_year
        person = spm_unit.members
        age = person("age", year)
        student = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        has_dependent_child = spm_unit.any(
            age < where(student, p.student, p.non_student)
        )
        immigration_eligible = (
            add(spm_unit, year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("sd_tanf_income_eligible", period)
        resources_eligible = spm_unit("sd_tanf_resources_eligible", period)
        return (
            has_dependent_child
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
