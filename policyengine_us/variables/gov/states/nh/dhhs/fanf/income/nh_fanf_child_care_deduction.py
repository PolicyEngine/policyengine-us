from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    SHARES_PER_DOLLAR,
    adult_on_ssi_amount,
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

        # Get child age and status
        age = person("age", period.this_year)
        is_child = person("is_child", period)
        # Per FAM 603.05, the deduction also covers an incapacitated parent
        # living in the employed person's home, at the age-2+ tier.
        incapacitated_parent = person("is_tax_unit_head_or_spouse", period) & person(
            "is_incapable_of_self_care", period.this_year
        )

        # Calculate max deduction per person based on employment status and age
        full_time_max = p.full_time.calc(age)
        part_time_max = p.part_time.calc(age)
        any_full_time_person = spm_unit.project(any_full_time)
        max_per_person = where(any_full_time_person, full_time_max, part_time_max)

        # Count children and incapacitated parents
        care_recipient = is_child | incapacitated_parent
        max_deduction_per_person = max_per_person * care_recipient
        total_max_deduction = spm_unit.sum(max_deduction_per_person)

        # Cap at actual care expenses.
        year = period.this_year
        adult_care_cents = spm_unit.sum(stored_cents(person("care_expenses", year)))
        care_cents = child_care_cents(spm_unit, year) + adult_care_cents
        care = where(
            spm_unit("nh_fanf_adult_on_ssi", period),
            adult_on_ssi_amount(spm_unit("childcare_expenses", period))
            + adult_on_ssi_amount(add(spm_unit, period, ["care_expenses"])),
            care_cents / SHARES_PER_DOLLAR,
        )

        return min_(care, total_max_deduction)
