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
        "an arm keeps its reported expenses when restored."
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
            # childcare_expenses holds the out-of-pocket amount, but it
            # allocates expenses to children, so a unit with no child nets its
            # own expenses here.
            pre_subsidy_expenses = spm_unit(
                "spm_unit_pre_subsidy_childcare_expenses", period
            )
            subsidies = spm_unit("child_care_subsidies", period)
            has_child = add(spm_unit, period, ["is_child"]) > 0
            child_expenses = spm_unit("childcare_expenses", period)
            # Colorado CCAP covers after-school care and Minnesota CCAP pays
            # separately billed registration fees. Include both before netting
            # aid, while honoring a supplied out-of-pocket amount.
            separate_expenses = add(
                spm_unit, period, ["after_school_expenses", "mn_ccap_registration_fee"]
            )
            has_separate_expenses = separate_expenses != 0
            if (
                (has_child & has_separate_expenses).any()
                and simulation._get_recorded_input_array("childcare_expenses", period)
                is None
            ):
                regular_expenses = add(
                    spm_unit, period, ["pre_subsidy_childcare_expenses"]
                )
                child_expenses = where(
                    has_separate_expenses,
                    regular_expenses + separate_expenses - subsidies,
                    child_expenses,
                )
            out_of_pocket_expenses = where(
                has_child,
                child_expenses,
                pre_subsidy_expenses + separate_expenses - subsidies,
            )
        earned_cap = spm_unit("spm_unit_head_spouse_earned_cap", period)
        return min_(work_expenses + max_(out_of_pocket_expenses, 0), earned_cap)
