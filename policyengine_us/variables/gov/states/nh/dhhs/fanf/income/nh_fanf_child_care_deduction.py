from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    SHARES_PER_DOLLAR,
    earlier_rules_amount,
    fanf_gross_income,
    stored_cents,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_minors_childcare_charge,
)


def child_care_cents(spm_unit, year):
    # The family's child care costs for the year, less subsidies, in cents.
    costs = spm_unit("childcare_expenses", year)
    simulation = spm_unit.simulation
    if has_input_for_period(
        simulation, "childcare_expenses", year
    ) or holds_dataset_inputs(simulation):
        # Entered, or what a survey family reported paying.
        return stored_cents(costs)
    # Take the bill and the subsidies to the cent before subtracting. Their
    # storage error can be large next to what is left.
    charges = get_minors_childcare_charge(spm_unit.members, year)
    total_charge = spm_unit.sum(charges)
    unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    subsidies = spm_unit("child_care_subsidies", year)
    # The children's shares of one unit's bill aren't whole cents. The bill is.
    is_split_bill = np.abs(total_charge - unit_bill) <= np.spacing(np.abs(unit_bill))
    bill_cents = where(
        is_split_bill, stored_cents(unit_bill), spm_unit.sum(stored_cents(charges))
    )
    # Storage moves the calculated costs by at most half a 32-bit step. Costs
    # with other parts, such as another state's rules, keep their own cents.
    calculated = max_(total_charge - subsidies, 0)
    is_calculated = np.abs(costs - calculated) <= np.spacing(np.abs(costs))
    return where(
        is_calculated,
        max_(bill_cents - stored_cents(subsidies), 0),
        stored_cents(costs),
    )


def care_bill_can_lose_cents(spm_unit, year):
    # From $131,072 on, storage can move a yearly amount by more than half a cent.
    charges = spm_unit.sum(get_minors_childcare_charge(spm_unit.members, year))
    bill = max_(charges, spm_unit("spm_unit_pre_subsidy_childcare_expenses", year))
    return max_(bill, spm_unit("child_care_subsidies", year)) >= 131_072


def care_costs(spm_unit, period):
    # The family's costs of child care and adult care for the month.
    year = period.this_year
    care_expenses = spm_unit.members("care_expenses", year)
    adult_care_cents = spm_unit.sum(stored_cents(care_expenses))
    return (child_care_cents(spm_unit, year) + adult_care_cents) / SHARES_PER_DOLLAR


def earlier_care_costs(spm_unit, period):
    # The same from the stored monthly amounts, as nh_fanf_uses_earlier_rules has it.
    adult_care = add(spm_unit, period, ["care_expenses"])
    return earlier_rules_amount(
        spm_unit("childcare_expenses", period)
    ) + earlier_rules_amount(adult_care)


def care_caps(spm_unit, period, parameters):
    # The most that a full-time and that a part-time employee can deduct.
    p = parameters(period).gov.states.nh.dhhs.fanf.income.child_care_deduction
    person = spm_unit.members
    age = person("age", period.this_year)
    is_child = person("is_child", period)
    # Per FAM 603.05, the deduction also covers an incapacitated parent
    # living in the employed person's home, at the age-2+ tier.
    incapacitated_parent = person("is_tax_unit_head_or_spouse", period) & person(
        "is_incapable_of_self_care", period.this_year
    )
    care_recipient = is_child | incapacitated_parent
    full_time_cap = spm_unit.sum(p.full_time.calc(age) * care_recipient)
    part_time_cap = spm_unit.sum(p.part_time.calc(age) * care_recipient)
    return full_time_cap, part_time_cap


def care_claimant_matters(spm_unit, period, parameters):
    # He-W 654.14(a)-(c) caps the costs by the earnings of the employed person
    # who claims them, and He-W 654.02(b)(3) takes them off that person's own
    # earnings. No entry says who claims them. It doesn't matter if each person
    # with earnings could claim all that the model deducts.
    p = parameters(period).gov.states.nh.dhhs.fanf.income
    earned = fanf_gross_income(
        spm_unit.members,
        period,
        parameters,
        "tanf_gross_earned_income",
        earlier_rules=False,
    )
    is_full_time = earned >= p.child_care_deduction.full_time_threshold
    full_time_cap, part_time_cap = care_caps(spm_unit, period, parameters)
    cap = where(spm_unit.any(is_full_time), full_time_cap, part_time_cap)
    deducted = min_(care_costs(spm_unit, period), cap)
    own_cap = where(
        is_full_time, spm_unit.project(full_time_cap), spm_unit.project(part_time_cap)
    )
    own_net = earned * (1 - p.earned_income_disregard.recipient_rate)
    can_claim_all = min_(own_cap, own_net) >= spm_unit.project(deducted)
    is_earner = earned > 0
    return (spm_unit.sum(is_earner) > 1) & spm_unit.any(is_earner & ~can_claim_all)


class nh_fanf_child_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF child/dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = "https://www.dhhs.nh.gov/famar_htm/index.htm#html/603_05_child_dependent_care_deduction_sr_12-04_07_12_fam_a.htm"
    defined_for = StateCode.NH

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve fractions through the strict income test and grant floor.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.fanf.income.child_care_deduction
        person = spm_unit.members

        # Determine if any earner is full-time (≥$377/month)
        earned_income = fanf_gross_income(
            person, period, parameters, "tanf_gross_earned_income"
        )
        is_full_time = earned_income >= p.full_time_threshold
        any_full_time = spm_unit.any(is_full_time)

        # Calculate max deduction based on employment status and ages
        full_time_cap, part_time_cap = care_caps(spm_unit, period, parameters)
        total_max_deduction = where(any_full_time, full_time_cap, part_time_cap)

        # Cap at actual care expenses.
        care = where(
            spm_unit("nh_fanf_uses_earlier_rules", period),
            earlier_care_costs(spm_unit, period),
            care_costs(spm_unit, period),
        )

        return min_(care, total_max_deduction)
