from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs


def subsidies_and_write_offs(spm_unit, period):
    """What subsidy programs take off a family's child care bills: their
    payments, and the charges their rules bar providers from collecting,
    which never reach the family."""
    return spm_unit("child_care_subsidies", period) + spm_unit(
        "child_care_charges_providers_absorb", period
    )


def reported_childcare_expenses(spm_unit, period):
    """Adjust reported payments by the reform's change in what subsidy
    programs take off the bill. A lower county rate can cut a payment
    without raising the family's share, because the provider absorbs the
    difference."""
    reported = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    baseline = spm_unit.simulation.baseline
    if baseline is None:
        return reported
    baseline_spm_unit = baseline.populations["spm_unit"]
    if not (
        np.array_equal(spm_unit.ids, baseline_spm_unit.ids)
        and np.array_equal(spm_unit.members.ids, baseline_spm_unit.members.ids)
        and np.array_equal(
            spm_unit.members_entity_id, baseline_spm_unit.members_entity_id
        )
    ):
        raise ValueError("The reform and baseline SPM-unit populations do not match.")
    change = subsidies_and_write_offs(spm_unit, period) - subsidies_and_write_offs(
        baseline_spm_unit, period
    )
    return reported - change


class childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child care expenses"
    definition_period = YEAR
    unit = USD

    def formula(spm_unit, period, parameters):
        # On its sample invoices in a January 13, 2026 memo on prekindergarten
        # and CCFAP tuition (PDF pages 1 and 6), Vermont's Child Development
        # Division takes the state's payment off tuition.
        pre_subsidy_childcare_expenses = add(
            spm_unit, period, ["pre_subsidy_childcare_expenses"]
        )
        return max_(
            pre_subsidy_childcare_expenses - subsidies_and_write_offs(spm_unit, period),
            0,
        )

    def formula_2024(spm_unit, period, parameters):
        if holds_dataset_inputs(spm_unit.simulation):
            has_child = add(spm_unit, period, ["is_child"]) > 0
            paid = max_(reported_childcare_expenses(spm_unit, period), 0)
            return where(has_child, paid, 0)
        return childcare_expenses.formula(spm_unit, period, parameters)
