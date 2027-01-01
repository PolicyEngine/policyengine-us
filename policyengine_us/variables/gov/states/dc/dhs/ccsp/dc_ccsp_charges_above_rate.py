from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    subsidy_in_effect,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    current_family_rules,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def dc_subsidy_agrees(spm_unit, year, yearly):
    """Allow less than a dollar of rounding in the annual subsidy."""
    payments = add(spm_unit, year, ["dc_ccsp"])
    entered_cents = np.rint(yearly.astype(np.float64) * 100)
    paid_cents = np.rint(payments.astype(np.float64) * 100)
    return np.abs(entered_cents - paid_cents) < 100


class dc_ccsp_charges_above_rate(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = (
        "DC Child Care Subsidy Program (CCSP) charges above the subsidy payment rate"
    )
    documentation = (
        "When DC pays, its payment plus the family copayment is the amount "
        "the District accepts for the subsidized children. The provider "
        "absorbs the rest of their bill. The model does not separate late "
        "pickup fees or agreed transportation costs from that bill. Entered "
        "shares_childcare_bill answers split a total bill. An entered yearly "
        "subsidy that differs from the calculated one leaves nothing to absorb."
    )
    defined_for = "dc_ccsp_eligible"
    reference = (
        # Section 5.4, PDF page 29
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        in_effect = all(
            subsidy_in_effect(spm_unit, name, period, parameters)
            for name in ("dc_ccsp", "dc_child_care_subsidies")
        )
        if (
            not in_effect
            or not current_family_rules(period)
            # An entered payment doesn't say which charges it covers.
            or has_input_for_period(simulation, "dc_ccsp", period)
        ):
            return spm_unit.filled_array(0)
        person = spm_unit.members
        year = period.this_year
        payable = child_rule(
            person, period, "dc_ccsp_eligible", "dc_ccsp_payable_child"
        )
        # A zero rate marks care without days or without a published rate.
        subsidized = payable & (person("dc_ccsp_maximum_subsidy_amount", period) > 0)
        young = person("dc_ccsp_child_age_eligible", period)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        # A family total can also pay for another child young enough for care.
        covered = where(spm_unit.any(young & ~subsidized), 0, bill)
        # Entered shares split the total equally among the people they name.
        share_name = "shares_childcare_bill"
        shares = reported(person, share_name, year) & person(share_name, year)
        sharers = spm_unit.sum(shares)
        in_care = spm_unit.sum(shares & subsidized)
        covered = where(sharers > 0, bill * in_care / max_(sharers, 1), covered)
        charge_name = "pre_subsidy_childcare_expenses"
        if has_input_for_period(simulation, charge_name, year):
            child = young | person("is_child", year)
            charge = person(charge_name, year).astype(np.float64)
            charges = np.rint(charge * 100) * child
            total = np.rint(bill.astype(np.float64) * 100)
            complete = spm_unit.sum(charges) == total
            by_child = spm_unit.sum(charges * subsidized) / 100
            # Charges that don't add up to the bill leave the split open.
            open_split = spm_unit.any(charges > 0) & ~complete
            covered = where(
                complete & (total > 0),
                by_child,
                where(open_split, 0, covered),
            )
        payment = spm_unit("dc_ccsp", period)
        fee = spm_unit("dc_ccsp_copay", period)
        above = covered / MONTHS_IN_YEAR - payment - fee
        # An entered yearly subsidy that differs from these payments doesn't say which
        # months it covers, and zero means no aid. Less than a dollar is rounding.
        yearly = spm_unit("child_care_subsidies", year)
        agrees = dc_subsidy_agrees(spm_unit, year, yearly)
        # Less than half a cent is a residue of the stored monthly amounts.
        return where(agrees & (payment > 0) & (above > 0.005), above, 0)
