from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
)


def reported_childcare_expenses(spm_unit, period):
    """Adjust reported payments by the reform's change in subsidies."""
    reported = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    simulation = spm_unit.simulation
    if not simulation.compares_with_current_law:
        return reported
    # A supplied value was checked against this simulation's IDs when it was
    # supplied; otherwise current law's value comes from the current-law copy.
    if simulation.supplied_current_law_value("child_care_subsidies", period) is None:
        current_law_spm_unit = simulation.current_law_simulation().populations[
            "spm_unit"
        ]
        if not (
            np.array_equal(spm_unit.ids, current_law_spm_unit.ids)
            and np.array_equal(spm_unit.members.ids, current_law_spm_unit.members.ids)
            and np.array_equal(
                spm_unit.members_entity_id, current_law_spm_unit.members_entity_id
            )
        ):
            raise ValueError(
                "The reform and baseline SPM-unit populations do not match."
            )
    subsidy_change = spm_unit("child_care_subsidies", period) - spm_unit.current_law(
        "child_care_subsidies", period
    )
    return reported - subsidy_change


class childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child care expenses"
    definition_period = YEAR
    documentation = (
        "What the family pays for child care after subsidies, as deductions in "
        "other programs read it. It leaves out an SPM unit's bill that goes to "
        "18-year-olds because no one in the unit is under 18, except in Texas, "
        "where it includes the whole bill."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # On its sample invoices in a January 13, 2026 memo on prekindergarten
        # and CCFAP tuition (PDF pages 1 and 6), Vermont's Child Development
        # Division takes the state's payment off tuition.
        bill = get_childcare_bill(spm_unit, period, minors_only=True)
        subsidies = spm_unit("child_care_subsidies", period)
        # What one provider collects above its bill pays none of another's.
        above_bills = spm_unit("child_care_subsidies_above_provider_bills", period)
        return max_(bill - (subsidies - above_bills), 0)

    def formula_2024(spm_unit, period, parameters):
        if holds_dataset_inputs(spm_unit.simulation):
            has_child = add(spm_unit, period, ["is_child"]) > 0
            paid = max_(reported_childcare_expenses(spm_unit, period), 0)
            return where(has_child, paid, 0)
        return childcare_expenses.formula(spm_unit, period, parameters)
