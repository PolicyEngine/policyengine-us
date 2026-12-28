from policyengine_us.model_api import *


class snap_counted_housing_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP counted housing cost"
    documentation = (
        "Housing costs that count toward the SNAP shelter deduction, before "
        "the utility allowance. A bill that an ineligible member pays counts "
        "at that member's counted share, a bill that an ineligible student pays "
        "doesn't count, and a bill that an eligible member "
        "pays counts in full. In Texas a prorated member pays every bill if "
        "no other household member has income. If the household also has a "
        "mortgage, child care or another bill and nobody has said who pays that "
        "one, rent and property tax are split evenly like it. They also are if "
        "snap_calculated_tanf_splits_bills_evenly is true. Rent and property tax "
        "count for the person they are entered for, so enter them for the ineligible "
        "member if that member pays them or is billed for them. Utility bills that "
        "count without an allowance (snap_actual_utility_expense) are added later "
        "and don't change how rent counts."
    )
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
        # Kansas, item 6520 (2)(a)
        "https://content.dcf.ks.gov/EES/KEESM/Current/keesm6500.htm",
        # Tennessee, paragraph (6)(c)1(iii)
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1240-01-02-.02",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Only expenses "either paid by or billed to the ineligible members"
        # are prorated (7 CFR 273.11(c)(2)(iii)). Rent and property tax are
        # entered for a person, so they count at that payer's share.
        paid = add(person, period, ["rent", "real_estate_taxes"])
        paid_by_members = spm_unit.sum(paid)
        # What an ineligible student pays isn't the household's expense.
        student = person("is_snap_ineligible_student", period)
        share = person("snap_payer_counted_share", period) * ~student
        counted = spm_unit.sum(paid * share)
        payer_share = counted / where(paid_by_members > 0, paid_by_members, 1)
        # The other costs, and a total that is entered directly, name no payer.
        total = add(spm_unit, period, ["housing_cost"])
        no_payer_share = spm_unit("snap_expense_counted_share", period)
        has_payer = min_(paid_by_members, total)
        # Next to a bill with an unknown payer, counting only the rent or the
        # property tax by payer can move the benefit away from the right amount,
        # because the two errors of an even split can offset each other. So all
        # bills stay evenly split until share_of_spm_unit_bills_paid is entered.
        # The cent allows for rounding in 32-bit storage.
        has_shared_bill = (total - has_payer > 0.01) | (
            spm_unit("snap_dependent_care_deduction", period) > 0
        )
        payer_is_known = spm_unit("snap_shared_bill_payer_is_known", period)
        split_evenly = spm_unit("snap_calculated_tanf_splits_bills_evenly", period) | (
            has_shared_bill & ~payer_is_known
        )
        payer_share = where(split_evenly, no_payer_share, payer_share)
        return no_payer_share * total + (payer_share - no_payer_share) * has_payer
