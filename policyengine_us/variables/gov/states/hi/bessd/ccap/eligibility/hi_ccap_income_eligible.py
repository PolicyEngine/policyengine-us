from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap._exhibits_before_2020 import (
    within_exhibit_iii_limit,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_family_unit_member import (
    family_members,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_countable_income import (
    annual_income_cents,
    within_monthly_limit,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_foster_placement import (
    HICCAPFosterPlacement,
)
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
        # waiver under (b)(1)(A) is only modeled through 2019, below.
        has_protective_services = (
            add(spm_unit, period, ["receives_or_needs_protective_services"]) > 0
        )
        exhibits = parameters(period).gov.states.hi.bessd.ccap.exhibits_before_2020
        if exhibits.in_effect:
            licensed = spm_unit.any(
                spm_unit.members("is_tax_unit_head_or_spouse", period.this_year)
                & spm_unit.members("is_licensed_foster_parent", period)
            )
            income_eligible = licensed | within_exhibit_iii_limit(
                spm_unit, period, exhibits
            )
        return income_eligible | has_protective_services

    def formula_2021_08_06(spm_unit, period, parameters):
        income = annual_income_cents(spm_unit, period, parameters)
        monthly_limit = spm_unit("hi_ccap_income_limit", period)
        protective_care = spm_unit.any(
            spm_unit.members("hi_ccap_court_ordered_protective_care", period)
        )
        # HAR 17-798.3-9(b)(1)(A) is independent of the case plan in (B).
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.hi.bessd.ccap.age
        licensed = spm_unit.any(
            person("is_tax_unit_head_or_spouse", year)
            & family_members(person, year, parameters)
            & person("is_licensed_foster_parent", period)
        )
        # As in hi_ccap, monthly hours or a monthly rate alone show care too.
        in_care = (
            (person("childcare_hours_per_week", year) > 0)
            | (person("hi_ccap_monthly_care_hours", period) > 0)
            | (person("hi_ccap_maximum_monthly_rate", period) > 0)
        )
        # Keep the protective-services proxy only for an unreported child.
        placement = person("hi_ccap_foster_placement", period)
        foster_care_needed = where(
            placement == HICCAPFosterPlacement.UNKNOWN,
            person("receives_or_needs_protective_services", year),
            (placement == HICCAPFosterPlacement.PLACED) & in_care,
        )
        child_in_care = spm_unit.any(
            (person("age", year) < p.protective_child_limit) & foster_care_needed
        )
        return (
            within_monthly_limit(income, monthly_limit)
            | protective_care
            | (licensed & child_in_care)
        )
