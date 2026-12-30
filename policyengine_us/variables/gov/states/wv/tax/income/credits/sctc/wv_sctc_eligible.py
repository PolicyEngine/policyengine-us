from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def _uses_verified_property_tax_facts(tax_unit, period):
    dv_claim = tax_unit("wv_sctc_disabled_veteran_credit_claim_status", period)
    return (
        tax_unit("wv_sctc_homestead_facts_available", period)
        | tax_unit("wv_sctc_income_facts_available", period)
        | tax_unit("wv_sctc_payment_facts_available", period)
        | (dv_claim != dv_claim.possible_values.UNKNOWN)
    )


def _models_families(simulation):
    """Whether family groups were given.

    Core otherwise puts everyone in one placeholder family with the id "family".
    """
    situation = getattr(simulation, "situation_input", None)
    if isinstance(situation, dict):
        return bool(situation.get("families"))
    return [str(i) for i in simulation.populations["family"].ids[:2]] != ["family"]


def _family_unit_size(tax_unit, period):
    """People in the family unit living in the home, for both credits' limits.

    A declared count wins. Otherwise count the modeled family, or the people on
    the return if that is larger or the household lists no families.
    """
    declared = tax_unit("wv_sctc_family_unit_size", period)
    size = tax_unit("tax_unit_size", period)
    if _models_families(tax_unit.simulation):
        size = max_(size, tax_unit.max(tax_unit.members.family.nb_persons()))
    return where(declared > 0, declared, size)


def _meets_sctc_income_limit(tax_unit, period, parameters, family_size):
    p = parameters(period).gov.states.wv.tax.income.credits.sctc
    state_group = tax_unit.household("state_group_str", period)
    income_limit = p.fpg_percentage * fpg(family_size, state_group, period, parameters)
    return tax_unit("adjusted_gross_income", period) <= income_limit


def _has_reported_covered_tax(tax_unit, period):
    """A positive SCTC-A tax amount entered without any of the verified facts."""
    covered_tax = tax_unit("wv_sctc_property_tax_paid_on_covered_value", period)
    return (
        np.isfinite(covered_tax)
        & (covered_tax > 0)
        & ~_uses_verified_property_tax_facts(tax_unit, period)
    )


def _has_full_homestead_exemption(tax_unit, period, parameters):
    p = parameters(period).gov.states.wv.tax.income.exemptions.homestead_exemption
    return tax_unit("wv_homestead_exemption", period) == p.max_amount


def _sctc_income_facts(tax_unit, period):
    agi = tax_unit("adjusted_gross_income", period)
    amt = tax_unit("alternative_minimum_tax", period)
    family_size = tax_unit("wv_sctc_family_unit_size", period)
    confirmed = tax_unit("wv_sctc_income_facts_available", period)
    valid = (
        confirmed
        & np.isfinite(agi)
        & np.isfinite(amt)
        & (amt >= 0)
        & (family_size >= 1)
    )
    return valid, amt, family_size


def _sctc_eligibility_facts(tax_unit, period, parameters):
    income_known, amt, family_size = _sctc_income_facts(tax_unit, period)
    income_eligible = _meets_sctc_income_limit(
        tax_unit, period, parameters, max_(family_size, 1)
    )
    homestead_known = tax_unit("wv_sctc_homestead_facts_available", period)
    homestead_qualified = tax_unit("wv_sctc_homestead_qualified", period)
    dv_claim = tax_unit("wv_sctc_disabled_veteran_credit_claim_status", period)
    dv_claimed = dv_claim == dv_claim.possible_values.CLAIMED
    dv_not_claimed = dv_claim == dv_claim.possible_values.NOT_CLAIMED
    known_ineligible = (
        (homestead_known & ~homestead_qualified)
        | (income_known & (~income_eligible | (amt > 0)))
        | dv_claimed
    )
    verified_eligible = (
        homestead_known
        & homestead_qualified
        & income_known
        & income_eligible
        & (amt == 0)
        & dv_not_claimed
    )
    # A reported SCTC-A amount uses the confirmed facts and relies on the modeled
    # income, family and homestead exemption for the rest.
    covered_tax = tax_unit("wv_sctc_property_tax_paid_on_covered_value", period)
    reported_eligible = (
        np.isfinite(covered_tax)
        & (covered_tax > 0)
        & ~known_ineligible
        & (
            (homestead_known & homestead_qualified)
            | _has_full_homestead_exemption(tax_unit, period, parameters)
        )
        & _meets_sctc_income_limit(
            tax_unit, period, parameters, _family_unit_size(tax_unit, period)
        )
        & (amt == 0)
    )
    return known_ineligible, verified_eligible | reported_eligible


class wv_sctc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the West Virginia senior citizens tax credit"
    reference = (
        "https://code.wvlegislature.gov/11-21-21/",
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=36",
        "https://tax.wv.gov/Documents/TaxForms/2021/it140.pdf#page=27",
        "https://tax.wv.gov/Documents/PIT/2022/PersonalIncomeTaxFormsAndInstructions.2022.pdf#page=35",
    )
    definition_period = YEAR
    defined_for = StateCode.WV

    def formula(tax_unit, period, parameters):
        federal_agi = tax_unit("adjusted_gross_income", period)

        p_sctc = parameters(period).gov.states.wv.tax.income.credits.sctc

        fpg = tax_unit("tax_unit_fpg", period)
        income_threshold = p_sctc.fpg_percentage * fpg

        meets_agi_condition = federal_agi <= income_threshold
        meets_homestead_exemption_condition = _has_full_homestead_exemption(
            tax_unit, period, parameters
        )

        return meets_agi_condition & meets_homestead_exemption_condition

    def formula_2025_01_01(tax_unit, period, parameters):
        _, known_eligible = _sctc_eligibility_facts(tax_unit, period, parameters)
        return known_eligible
