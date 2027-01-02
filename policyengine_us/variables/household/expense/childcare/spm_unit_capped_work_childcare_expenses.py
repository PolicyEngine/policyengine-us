from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    listed_amounts,
)
from policyengine_us.variables.household.expense.childcare.childcare_expenses import (
    reported_childcare_expenses,
)

# The child care charges each program's regular write-off comes out of.
COVERED_CHARGES = {
    "co_child_care_subsidies": "co_ccap_covered_childcare_charges",
    "oh_child_care_subsidies": "oh_ccap_covered_childcare_charges",
}


class spm_unit_capped_work_childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit work and childcare expenses"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Over a dataset, the child care part keeps the reported amount under "
        "baseline policy and moves by the change in subsidies, and in charges "
        "a subsidy program bars the provider from collecting, under a reform, "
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
        "For household SPM calculations, enter regular care costs before "
        "subsidies in spm_unit_pre_subsidy_childcare_expenses. Enter "
        "after-school costs before "
        "subsidies in after_school_expenses. The SPM expense subtracts "
        "only subsidies that can pay the combined bills. A Vermont provider "
        "can apply an excess payment to the same child's after-school care. "
        "From 2026, mark Vermont siblings at each shared UPK program with "
        "vt_ccfap_shares_upk_program or vt_ccfap_shares_second_upk_program "
        "to combine charges after UPK (or one unit bill covering only that "
        "program with a preschooler and reported free care), since otherwise "
        "each payment offsets only that child's own reported charge. "
        "The expense also excludes charges in "
        "them that a subsidy program bars the provider from collecting. To set "
        "the capped work and child care expense directly, supply "
        "spm_unit_capped_work_childcare_expenses; in a simulation with more "
        "than one SPM unit, supply it for every unit, because a value given "
        "for one unit sets the others to zero.\n\n"
        "The SPM reads each unit's own spm_unit_pre_subsidy_childcare_expenses "
        "as the regular bill, not person-level pre_subsidy_childcare_expenses, "
        "though person-level bills can still set modeled subsidies. A "
        "person-level input "
        "for one person fills every person's row in the simulation, so reading "
        "it would set other units' regular bills to zero. Child care expenses "
        "are floored at zero and capped by spm_unit_head_spouse_earned_cap "
        "before adding work expenses, which are not capped."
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
            after_school_expenses = add(spm_unit, period, ["after_school_expenses"])
            regular_expenses = spm_unit(
                "spm_unit_pre_subsidy_childcare_expenses", period
            )
            # The charges providers absorb come from each covered child's
            # charges. Where those add up to more than the regular bill, the
            # difference isn't in the bill, so it can't come off it either.
            # After-school care has its own bill, which holds all its charges.
            charges = listed_amounts(spm_unit, period, parameters, COVERED_CHARGES)
            unbilled = max_(charges - regular_expenses, 0)
            absorbed = spm_unit("child_care_charges_providers_absorb", period) - min_(
                spm_unit("regular_child_care_charges_providers_absorb", period),
                unbilled,
            )
            absorbed = max_(absorbed, 0)
            subsidies = spm_unit("child_care_subsidies", period)
            person = spm_unit.members
            above_bills = spm_unit("child_care_subsidies_above_provider_bills", period)
            after_school_paid = spm_unit.sum(
                min_(
                    person("vt_ccfap_payment_above_bill", period),
                    person("after_school_expenses", period),
                )
            )
            kept_by_providers = max_(above_bills - after_school_paid, 0)
            subsidies = subsidies - kept_by_providers
            # School Readiness covers only regular care. A directly entered
            # subsidy with no modeled payment keeps the ordinary treatment.
            in_florida = spm_unit.household("state_code", period) == StateCode.FL
            if np.any(in_florida):
                # The subsidies no longer hold what providers keep above the bills.
                covered = min_(subsidies, spm_unit("fl_sr", period) - above_bills)
                beyond_regular = max_(covered - regular_expenses, 0)
                subsidies = subsidies - where(in_florida, beyond_regular, 0)
            out_of_pocket_expenses = (
                regular_expenses + after_school_expenses - subsidies - absorbed
            )
        childcare_cap = spm_unit("spm_unit_head_spouse_earned_cap", period)
        return work_expenses + min_(max_(out_of_pocket_expenses, 0), childcare_cap)
