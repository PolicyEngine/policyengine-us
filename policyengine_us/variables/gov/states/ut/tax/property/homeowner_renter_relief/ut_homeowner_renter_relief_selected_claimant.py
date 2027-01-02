from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ut.tax.property.homeowner_renter_relief.ut_homeowner_renter_relief_candidate_income import (
    ancestor_exclusions,
)
from policyengine_us.variables.gov.states.ut.tax.property.homeowner_renter_relief.ut_homeowners_credit import (
    homeowner_amount,
)
from policyengine_us.variables.gov.states.ut.tax.property.homeowner_renter_relief.ut_renters_credit import (
    renter_amount,
)


class ut_homeowner_renter_relief_selected_claimant(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Selected claimant for Utah Homeowner's/Renter's Relief"
    definition_period = YEAR
    reference = (
        "https://le.utah.gov/xcode/Title59/Chapter2A/C59-2a_2026010120250507.pdf#page=1"
    )
    defined_for = StateCode.UT

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        pre_eligible = person.tax_unit(
            "ut_homeowner_renter_relief_pre_one_claimant_eligible", period
        )
        claimant = person("is_tax_unit_head_or_spouse", period)
        age = person("age", period)
        competing = (
            person.household.sum(pre_eligible & person("is_tax_unit_head", period)) > 1
        )
        if np.any(competing):
            # Section 59-2a-101(5)(c) allows the household to choose.
            # Compare before applying the one-claimant eligibility limit.
            rent = add(tax_unit, period, ["rent"])
            taxes = add(tax_unit, period, ["real_estate_taxes"])
            amount = renter_amount(
                tax_unit, period, parameters, rent
            ) + homeowner_amount(tax_unit, period, parameters, taxes)
            cents = np.rint(amount * 100)
            units = tax_unit.members_entity_id
            displaced = np.zeros(tax_unit.count, dtype=bool)
            for year, payment in ((period, rent), (period.last_year, taxes)):
                payer = competing & pre_eligible & (payment[units] > 0)
                if not np.any(payer):
                    continue
                entered = reported(
                    person.household.reference_entity,
                    "ut_homeowner_renter_relief_household_income",
                    year,
                )
                payer = payer & ~person.household.reference_entity.project(entered)
                if not np.any(payer):
                    continue
                for member, excluded in ancestor_exclusions(tax_unit, year, parameters):
                    higher = (
                        payer
                        & excluded
                        & claimant[member]
                        & pre_eligible[member]
                        & (units != units[member])
                        & (cents[units] > cents[units[member]])
                    )
                    np.logical_or.at(displaced, units[member], higher)
            pre_eligible = pre_eligible & ~displaced[units]
        claimant_rank = person.get_rank(
            person.household,
            -age,
            condition=claimant & pre_eligible,
        )
        return tax_unit.any(claimant & pre_eligible & (claimant_rank == 0))
