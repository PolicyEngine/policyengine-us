from policyengine_us.model_api import *


def unearned_income_without_support(person, period):
    # Gross unearned income includes child support, which South Dakota excludes
    # unless it is passed through to the assistance unit.
    return person("tanf_gross_unearned_income", period) - person(
        "child_support_received", period
    )


def income_of_members_and_parents(spm_unit, period, income):
    person = spm_unit.members
    member = person("sd_tanf_is_assistance_unit_member", period)
    parent = person("sd_tanf_parent_of_dependent_child", period)
    child = person("sd_tanf_dependent_child", period)
    count_all = spm_unit(
        "sd_tanf_uses_earlier_rules", period.this_year
    ) | ~spm_unit.any(child)
    return where(
        count_all,
        spm_unit.sum(income),
        spm_unit.sum(where(member | parent, income, 0)),
    )


class sd_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:10:03:04",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A06.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/7076.pdf#page=1",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        income = unearned_income_without_support(spm_unit.members, period)
        return income_of_members_and_parents(spm_unit, period, income)

    def formula_2009_12_21(spm_unit, period, parameters):
        person = spm_unit.members
        interest = add(person, period, ["interest_income"])
        non_trust_interest = person("sd_tanf_non_trust_interest", period)
        exempt_interest = min_(max_(non_trust_interest, 0), max_(interest, 0))
        income = unearned_income_without_support(person, period) - exempt_interest
        # Support passed through to the assistance unit counts whoever at home has
        # the entry, for example a grandmother who receives it for the child.
        support_received = person("sd_tanf_child_support_received", period)
        return income_of_members_and_parents(spm_unit, period, income) + spm_unit.sum(
            max_(support_received, 0)
        )
