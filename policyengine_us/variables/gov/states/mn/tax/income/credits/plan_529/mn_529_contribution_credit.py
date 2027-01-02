from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)


def credit_limit(tax_unit, period, parameters):
    """The largest credit that the return's income leaves."""
    p = parameters(period).gov.states.mn.tax.income.credits.plan_529
    agi = tax_unit("adjusted_gross_income", period)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    rate = p.reduction_rate[status]
    maximum = p.maximum - rate * max_(0, agi - p.reduction_start)
    # Through 2018 subd. 2(d)(1) reduces up to an income of its own, and only
    # above it is the maximum $250. Since 2019 the reduction stops at $250.
    floored = max_(p.joint_minimum, maximum)
    first = where(agi > p.joint_floor_start, floored, maximum)
    second = rate * max_(0, agi - p.second_reduction_start)
    return max_(0, where(joint, first - second, maximum))


def own_dependents(tax_unit, period):
    """Keep another return's role flags from excluding a spouse's payment."""
    person = tax_unit.members
    dependent = person("is_tax_unit_dependent", period)
    flags = ("is_tax_unit_head", "is_tax_unit_spouse", "is_tax_unit_dependent")
    entries = [reported(person, flag, period) for flag in flags]
    entered = np.any(entries, axis=0)
    if not entered.any():
        return dependent
    # A true head or spouse flag identifies a filer even if the partner is blank.
    filer = (entries[0] & person("is_tax_unit_head", period)) | (
        entries[1] & person("is_tax_unit_spouse", period)
    )
    named = tax_unit.project(tax_unit.any(filer))
    status = tax_unit("filing_status", period)
    stated = reported(tax_unit, "filing_status", period)
    joint = status == status.possible_values.JOINT
    # Core fills blank flags with false when another return supplies one.
    # A child's flag does not specify the roles of the marital pair.
    blank = (
        ~(entered & ~filer)
        & ~person.tax_unit("tax_unit_roles_supplied", period)
        & ~person("is_separated", period)
    )
    marital_unit = person.marital_unit
    unit = tax_unit.members_entity_id
    pair = (
        (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(blank) == 2)
        & (marital_unit.min(unit) == marital_unit.max(unit))
    )
    # A joint election alone cannot distinguish two couples. A filer's
    # parents can be the oldest pair without being the filing couple.
    candidate = pair & ~marital_unit.any(person("is_parent_of_filer_or_spouse", period))
    # A false flag on just one member still leaves a possible filing pair.
    married = (
        (marital_unit.nb_persons() == 2)
        & (marital_unit.min(unit) == marital_unit.max(unit))
        & ~marital_unit.any(person("is_separated", period))
    )
    # Denying different roles still allows one head and one spouse.
    no_head = (entries[0] & ~person("is_tax_unit_head", period)) | (
        entries[2] & dependent
    )
    no_spouse = (entries[1] & ~person("is_tax_unit_spouse", period)) | (
        entries[2] & dependent
    )
    nonfilers = (marital_unit.sum(entered & ~filer) == 2) & (
        (marital_unit.sum(no_head) == 2)
        | (marital_unit.sum(no_spouse) == 2)
        | marital_unit.any(no_head & no_spouse)
    )
    rival = (
        married
        & ~nonfilers
        & ~marital_unit.any(person("is_parent_of_filer_or_spouse", period))
    )
    only_pair = tax_unit.sum(rival) == 2
    # An adult supporting the return may have pension or interest income
    # instead of wages. Resolve their parent IDs within this return.
    income = (
        (person("earned_income", period) != 0)
        | (person("taxable_pension_income", period) != 0)
        | (person("taxable_interest_income", period) != 0)
        | (person("non_qualified_dividend_income", period) != 0)
        | (person("qualified_dividend_income", period) != 0)
    )
    outside_income = (
        income
        | (person("rental_income", period) != 0)
        | (person("farm_income", period) != 0)
        | (person("partnership_income", period) != 0)
        | (person("capital_gains", period) != 0)
        | (person("taxable_ira_distributions", period) != 0)
        | (person("total_unemployment_compensation", period) != 0)
    )
    outside_adult = ~candidate & ~person("is_child", period) & outside_income
    first, second = tax_unit_parent_indices(person, period)
    names_pair = ((first >= 0) & candidate[first]) | ((second >= 0) & candidate[second])
    pair_income = tax_unit.any(candidate & income)
    supported_parents = ~pair_income & tax_unit.any(outside_adult & names_pair)
    # Without status, require support from the pair when a nonspouse
    # entry would otherwise exclude them. A minor's wages do not veto it.
    identifiable = ~tax_unit.any(outside_adult) & (pair_income | ~tax_unit.any(entered))
    own_entry = tax_unit.any(entered)
    inferred = candidate & tax_unit.project(
        ~own_entry | (only_pair & ~supported_parents & (stated | identifiable))
    )
    couple = (
        pair
        & tax_unit.project(
            ~stated | joint | (~own_entry & (status == status.possible_values.SEPARATE))
        )
        & where(named, marital_unit.any(filer), inferred)
    )
    return dependent & ~couple


def net_529_contributions(tax_unit, period):
    # 2017 Minn. Laws, 1st Spec. Sess., ch. 1, art. 1, sec. 7.
    # The subtraction starts in the same tax year as the credit.
    # https://www.revisor.mn.gov/laws/2017/1/1/#laws.1.7.0
    if period.start.year < 2017:
        return tax_unit.filled_array(0.0)
    # Schedule M1529, line 1 counts only what the filer and spouse paid.
    person = tax_unit.members
    payments = person("investment_in_529_plan_indv", period)
    dependent = own_dependents(tax_unit, period)
    total = tax_unit("investment_in_529_plan", period)
    # 2026 Schedule M1529, Line Instructions: round to the nearest whole
    # dollar. An exact match to the filers' own payments takes precedence.
    total_cents = np.rint(total.astype(np.float64) * 100)
    # Match the stored return total's precision before comparing cents.
    payment_cents = np.rint(
        tax_unit.sum(payments.astype(np.float64)).astype(np.float32).astype(np.float64)
        * 100
    )
    filer_cents = np.rint(tax_unit.sum(payments.astype(np.float64) * ~dependent) * 100)
    whole_dollars = (total_cents == np.floor(payment_cents / 100 + 0.5) * 100) & (
        total_cents != filer_cents
    )
    includes_dependents = (total_cents >= payment_cents) | whole_dollars
    own = where(
        includes_dependents,
        total - tax_unit.sum(payments * dependent),
        max_(total, tax_unit.sum(payments * ~dependent)),
    )
    # Subd. 1(b)(1): contributions count less the year's withdrawals.
    return max_(0, own - tax_unit("withdrawals_from_529_plans", period))


class mn_529_contribution_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota 529 contribution credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0684#stat.290.0684.2"
    defined_for = StateCode.MN

    def formula_2017(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.plan_529
        claims = tax_unit("mn_claims_529_credit", period)
        contributions = net_529_contributions(tax_unit, period)
        limit = credit_limit(tax_unit, period, parameters)
        return claims * min_(p.rate * contributions, limit)
