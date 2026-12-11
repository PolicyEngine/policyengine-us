from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.household.expense.childcare.childcare_expenses import (
    reported_childcare_expenses,
)


class spm_unit_capped_work_childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit work and childcare expenses"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Over a dataset, the child care part keeps the reported amount under "
        "baseline policy and moves by the change in subsidy under a reform, "
        "which it reads from the reform's baseline arm. Core builds that arm "
        "only for a reform passed as reform=, and apply_reform builds none. A "
        "simulation built with reform= keeps its arm, under baseline policy, "
        "through any reform applied later. A reformed system passed as "
        "tax_benefit_system=, or apply_reform on a simulation built without "
        "reform=, leaves no arm, so the expense keeps the reported amount. "
        "export_source_inputs marks a snapshot of a dataset simulation, "
        "and extract_person marks a situation extracted from one. A "
        "simulation built from a marked snapshot or situation follows the "
        "same rule. Dataset simulations with a baseline arm cannot be dumped "
        "because Core restores only one arm. A dataset simulation without "
        "an arm keeps its reported expenses when restored.\n\n"
        "For a household situation, a unit without children subtracts "
        "subsidies from its unit-level bill and any separate after-school "
        "bill. A unit with children and a nonzero total after_school_expenses "
        "subtracts subsidies from its person-level regular and after-school "
        "bills, even if childcare_expenses was supplied. With children and "
        "no after-school bill, the unit uses its supplied or computed "
        "childcare_expenses. Child care expenses are floored at zero before "
        "adding work expenses and applying the earnings cap."
    )
    reference = "https://www2.census.gov/programs-surveys/supplemental-poverty-measure/datasets/spm/spm_techdoc.pdf#page=17"

    def formula_2024(spm_unit, period, parameters):
        work_expenses = spm_unit("spm_unit_work_expenses", period)
        # The SPM subtracts what parents paid for child care, and child care
        # is not among its noncash benefits, so a subsidy lowers this expense
        # rather than adding to resources.
        simulation = spm_unit.simulation
        if holds_dataset_inputs(simulation):
            out_of_pocket_expenses = reported_childcare_expenses(spm_unit, period)
        else:
            has_child = add(spm_unit, period, ["is_child"]) > 0
            after_school_expenses = add(spm_unit, period, ["after_school_expenses"])
            subsidies = spm_unit("child_care_subsidies", period)
            regular_expenses = where(
                has_child,
                add(spm_unit, period, ["pre_subsidy_childcare_expenses"]),
                spm_unit("spm_unit_pre_subsidy_childcare_expenses", period),
            )
            # The shared expense covers regular care for units with children.
            # Net the gross bills when there is a separate bill or no child.
            out_of_pocket_expenses = where(
                has_child & (after_school_expenses == 0),
                spm_unit("childcare_expenses", period),
                regular_expenses + after_school_expenses - subsidies,
            )
        earned_cap = spm_unit("spm_unit_head_spouse_earned_cap", period)
        return min_(work_expenses + max_(out_of_pocket_expenses, 0), earned_cap)
