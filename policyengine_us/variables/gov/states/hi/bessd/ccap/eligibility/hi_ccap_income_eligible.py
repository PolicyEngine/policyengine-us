from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class hi_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Hawaii CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        # PDF pages 19, 73
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=15",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.income
        countable_income = spm_unit("hi_ccap_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        # Monthly gross income must not exceed 85% of the State Median
        # Income for a family of the same size (HAR 17-798.2-9(b)(1)).
        annual_smi = smi(size, state, period.this_year, parameters)
        monthly_limit = annual_smi * p.smi_rate / MONTHS_IN_YEAR
        income_eligible = countable_income <= monthly_limit
        # The income test is waived for family units receiving child
        # protective services (HAR 17-798.2-9(b)(1)(B)). The foster-parent
        # waiver under (b)(1)(A) is not modeled because no licensed
        # foster-parent input exists at the moment.
        has_protective_services = (
            add(spm_unit, period, ["receives_or_needs_protective_services"]) > 0
        )
        return income_eligible | has_protective_services

    def formula_2021_08_06(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap
        exhibit = p.exhibit_ii
        countable_income = spm_unit("hi_ccap_countable_income", period)
        size = spm_unit("hi_ccap_family_size", period.this_year)
        limits = np.asarray(exhibit.income_limits)
        row = min_(max_(size, 1), limits.size) - 1
        additional_people = max_(size - limits.size, 0)
        monthly_limit = (
            limits[row] + additional_people * exhibit.additional_person_income_limit
        )

        person = spm_unit.members
        child = person("age", period.this_year) < p.age.protective_child_limit
        protective_services = person(
            "receives_or_needs_protective_services", period.this_year
        )
        court_supervision = person("is_under_court_supervision", period.this_year)
        # Court supervision represents the court-ordered child care case plan.
        protective_care = spm_unit.any(child & protective_services & court_supervision)
        return (countable_income <= monthly_limit) | protective_care
