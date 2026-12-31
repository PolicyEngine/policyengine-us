from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    entered_amount,
    exact_share,
)


def snap_housing_costs(spm_unit, period):
    """Monthly interest and other bills by payer, and all costs except that interest."""
    person = spm_unit.members
    year = period.this_year
    # A total entered for one home fills the other homes' housing_cost
    # with zeros. Only an actual entry (including zero) replaces the bills.
    direct = np.zeros(spm_unit.count, dtype=bool)
    if has_input_for_period(spm_unit.simulation, "housing_cost", year):
        entries = own_entries(spm_unit, "housing_cost", [period])
        if entries is None:
            # A whole-array input has no individual situation records.
            direct[:] = True
        else:
            direct = np.array([value is not None for (value,) in entries])

    mortgage = entered_amount(spm_unit("mortgage_payments", year))
    # 7 CFR 273.9(d)(6)(ii)(A): continuing charges for the occupied home.
    # A complete payment already includes interest. Do not infer principal.
    use_interest = ~direct & (mortgage == 0)
    interest = where(
        spm_unit.project(use_interest),
        entered_amount(person("home_mortgage_interest", year)),
        0,
    )
    paid = entered_amount(person("rent", year)) + entered_amount(
        person("real_estate_taxes", year)
    )
    total = (
        spm_unit.sum(paid)
        + mortgage
        + entered_amount(spm_unit("homeowners_association_fees", year))
        + entered_amount(spm_unit("homeowners_insurance", year))
    )
    if direct.any():
        total = where(direct, entered_amount(spm_unit("housing_cost", year)), total)
    return tuple(cost / MONTHS_IN_YEAR for cost in (interest, paid, total))


class snap_counted_housing_cost(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP counted housing cost"
    documentation = (
        "Housing costs that count toward the SNAP shelter deduction, before "
        "the utility allowance. A bill that an ineligible member pays counts "
        "at that member's counted share, and a bill that an eligible member "
        "pays counts in full. In Texas a prorated member pays every bill if "
        "no other household member has income. If the household also has a "
        "mortgage, child care or another bill and nobody has said who pays that "
        "one, rent and property tax are split evenly like it. Rent and property "
        "tax count for the person they are entered for, so enter them for the "
        "ineligible member if that member pays them or is billed for them. Mortgage "
        "interest always counts for the person it is entered for. Utility "
        "bills that count without an allowance (snap_actual_utility_expense) are added later "
        "and don't change how rent counts."
    )
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(ii)(A)",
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
        # are prorated (7 CFR 273.11(c)(2)(iii)).
        interest, paid, total = snap_housing_costs(spm_unit, period)
        share = exact_share(person("snap_payer_counted_share", period))
        # The interest is entered for its payer, whoever pays the other bills.
        counted_interest = spm_unit.sum(interest * share)
        paid_by_members = spm_unit.sum(paid)
        counted = spm_unit.sum(paid * share)
        payer_share = counted / where(paid_by_members > 0, paid_by_members, 1)
        # The other costs, and a total that is entered directly, name no payer.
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
        split_evenly = has_shared_bill & ~payer_is_known
        payer_share = where(split_evenly, no_payer_share, payer_share)
        return (
            counted_interest
            + no_payer_share * total
            + (payer_share - no_payer_share) * has_payer
        )
