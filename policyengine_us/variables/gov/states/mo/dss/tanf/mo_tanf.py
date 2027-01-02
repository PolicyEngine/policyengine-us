from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import CENTS, cash_assets_without, in_cents
from policyengine_us.variables.gov.states.mo.dss.tanf.income.mo_tanf_deemed_stepparent_income import (
    deemed_by_recipient,
)


class mo_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
        # 13 CSR 40-2.310(14): payments lowered to the whole dollar; no
        # payment below $10.
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf#page=36",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-010-15/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/",
    )
    defined_for = "mo_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("mo_tanf_maximum_benefit", period)
        countable_income = spm_unit("mo_tanf_countable_income", period)
        p = parameters(period).gov.states.mo.dss.tanf
        ordinary = grant(maximum_benefit, countable_income, p.minimum_payment)
        split, _, combined = separate_cases(spm_unit, period, parameters)
        return where(split, combined, ordinary)


def grant(maximum_benefit, countable_income, minimum_payment):
    benefit = max_(maximum_benefit - countable_income, 0)
    capped_benefit = min_(benefit, maximum_benefit)
    # Missouri lowers the deficit to whole dollars and pays no grant
    # below $10 under 13 CSR 40-2.310(14). Round to four decimals
    # before flooring to remove float32 error from earned disregards.
    # This precision policy can change deficits within $0.00005 of a
    # dollar; cents-valued deficits keep their whole-dollar floor.
    payment = np.floor(np.round(capped_benefit, 4))
    return where(payment >= minimum_payment, payment, 0)


def table_amount(table, size):
    row = np.clip(size, 1, table.base_table_max_size)
    extra = max_(size - table.base_table_max_size, 0)
    return table.amount[row] + extra * table.additional_person_increment


def separate_cases(spm_unit, period, parameters):
    """DSS 0210.005.45 requires a separate budget for each parent."""
    person = spm_unit.members
    case = person("mo_tanf_double_stepparent_case", period)
    split = spm_unit.any(case > 0)
    if not np.any(split):
        return split, False, 0

    p = parameters(period).gov.states.mo.dss.tanf
    year = period.this_year
    payable = person("mo_tanf_is_assistance_unit_member", period) & person(
        "mo_tanf_immigration_status_eligible", period
    )
    budget = person("mo_tanf_is_income_budget_member", period)
    earner = budget & ~person("is_mo_tanf_earned_income_exempt", period)
    earned = person("mo_tanf_gross_earned_income_person", period) * earner
    deductions = person("mo_tanf_earned_income_deductions_person", period) * earner
    qualifies = person("mo_tanf_qualifies_for_two_thirds_disregard", period)
    new_spouse = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
    unearned = add(person, period, p.income.sources.unearned) * budget * ~new_spouse
    unearned += deemed_by_recipient(spm_unit, period, parameters)
    excluded = new_spouse | person("mo_tanf_receives_excluding_benefit", period)
    accounts = ["bank_account_assets", "stock_assets", "bond_assets"]

    # With earnings, entered child charges must account for the net bill.
    bill = person.spm_unit("childcare_expenses", period)
    charges = in_cents(person("pre_subsidy_childcare_expenses", year))
    child = person("mo_tanf_dependent_child", period)
    spouses = (case > 0) & ~child
    care = where((bill > 0) & child, charges, 0) + in_cents(
        person("care_expenses", year)
    )
    care = care / (CENTS * MONTHS_IN_YEAR)
    adult = person("is_adult", year) & person("is_incapable_of_self_care", year)
    schedule = p.child_care_deduction.amount
    cap = schedule.calc(where(adult, schedule.thresholds[1], person("age", year)))
    cap *= adult | child
    # 13 CSR 40-2.310(9)(A)5 limits the charge for each person separately.
    deductible = min_(care, cap)

    eligible = np.zeros(spm_unit.count, dtype=bool)
    combined = np.zeros(spm_unit.count)
    for number in (1, 2):
        own = case == number
        size = spm_unit.sum(own & payable).astype(int)
        need = table_amount(p.standard_of_need, size)
        maximum = table_amount(p.maximum_benefit, size)
        wages = spm_unit.sum(own * earned)
        other = spm_unit.sum(own * unearned)
        # 13 CSR 40-2.310(10)-(13). Only the two-thirds disregard
        # reduces earnings in the standard of need test.
        rate = p.earned_income_disregard.two_thirds_disregard.percentage
        disregard = spm_unit.sum(own * earned * qualifies) * rate
        for_need = max_(wages - disregard, 0) + other
        # Only a sole earning case can take adult care outside its budget.
        # With two earners, leave a spouse's care in that spouse's case.
        other_earns = person.spm_unit.any((case > 0) & ~own & (earned > 0))
        covered = own | (adult & ~child & ~other_earns)
        care_cost = spm_unit.sum(covered * deductible)
        counted = max_(wages - spm_unit.sum(own * deductions) - care_cost, 0) + other
        # 13 CSR 40-2.310(3) counts both spouses but only this case's children.
        resources = cash_assets_without(
            spm_unit, year, excluded | ~(own | spouses), accounts
        )
        passes = (
            (size > 0)
            & (wages + other < need * p.income_limit.rate)
            & (for_need < need)
            & (counted < maximum)
            & (round_to_cents(resources) <= p.resource_limit.amount)
        )
        eligible |= passes
        combined += passes * grant(maximum, counted, p.minimum_payment)
    return split, eligible, combined
