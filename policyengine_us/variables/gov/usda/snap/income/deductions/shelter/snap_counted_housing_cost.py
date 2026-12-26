from policyengine_us.model_api import *


class snap_counted_housing_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP counted housing cost"
    documentation = (
        "Housing costs that count toward the SNAP shelter deduction, before "
        "the utility allowance. A bill that an ineligible member pays counts "
        "at that member's counted share, and a bill that an eligible member "
        "pays counts in full. In Texas a prorated member pays every bill if "
        "no other household member has income."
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
        counted = spm_unit.sum(paid * person("snap_payer_counted_share", period))
        payer_share = counted / where(paid_by_members > 0, paid_by_members, 1)
        # The other costs, and a total that is entered directly, name no payer.
        total = add(spm_unit, period, ["housing_cost"])
        no_payer_share = spm_unit("snap_expense_counted_share", period)
        has_payer = min_(paid_by_members, total)
        return no_payer_share * total + (payer_share - no_payer_share) * has_payer
