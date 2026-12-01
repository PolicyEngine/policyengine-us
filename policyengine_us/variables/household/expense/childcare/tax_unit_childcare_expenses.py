from policyengine_us.model_api import *


class tax_unit_childcare_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Childcare expenses"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        # distribute the SPM unit's childcare expenses evenly across
        # children in SPM unit's Tax units
        spm_unit = tax_unit.spm_unit
        spm_unit_childcare = spm_unit("childcare_expenses", period)
        spm_unit_count_children = add(spm_unit, period, ["is_child"])
        tax_unit_count_children = add(tax_unit, period, ["is_child"])
        # avoid array divide-by-zero warning by not using where() function
        # see the following GitHub issue for more details:
        # https://github.com/PolicyEngine/policyengine-us/issues/2494
        child_ratio = np.zeros_like(spm_unit_count_children)
        mask = spm_unit_count_children > 0
        child_ratio[mask] = (
            tax_unit_count_children[mask] / spm_unit_count_children[mask]
        )
        use_provider_bills = (
            tax_unit.household("state_code", period) == StateCode.VT
        ) & (spm_unit_childcare > 0)
        if not use_provider_bills.any():
            return spm_unit_childcare * child_ratio

        # Attribute Vermont's provider balances to the care recipient's return.
        person = tax_unit.members
        bill = max_(add(person, period, ["vt_ccfap_child_bill"]), 0)
        payment = add(person, period, ["vt_ccfap_child_payment"])
        covered = min_(bill, max_(payment, 0))
        unit_bill = spm_unit.sum(bill)
        unit_covered = spm_unit.sum(covered)
        # If the aggregate subsidy is reduced, restore the corresponding part
        # of each provider's covered charge to the family's balance.
        actual_covered = np.clip(unit_bill - spm_unit_childcare, 0, unit_covered)
        covered_fraction = np.divide(
            actual_covered,
            unit_covered,
            out=np.zeros_like(actual_covered),
            where=unit_covered > 0,
        )
        unit_balance = unit_bill - actual_covered
        tax_balance = tax_unit.sum(bill) - tax_unit.sum(covered) * covered_fraction
        provider_ratio = np.divide(
            tax_balance,
            unit_balance,
            out=child_ratio.copy(),
            where=unit_balance > 0,
        )
        return spm_unit_childcare * where(
            use_provider_bills, provider_ratio, child_ratio
        )
