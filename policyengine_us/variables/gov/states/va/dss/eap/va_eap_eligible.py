from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_last_fall_known import (
    _entered,
    va_eap_lived_elsewhere_last_fall,
)


def _application_housing(spm_unit, period, known):
    prior = period.last_year
    household = spm_unit.simulation.populations["household"]

    def fact(name, owner=spm_unit):
        entered = _entered(owner, name, prior, unknown=False)
        if owner is household:
            entered = spm_unit.value_from_first_person(household.project(entered))
            owner = spm_unit.household
        return where(known & entered, owner(name, prior), owner(name, period))

    current = spm_unit("heating_type", period).decode_to_str()
    if not known.any():
        return (
            current,
            spm_unit("has_heating_expense", period),
            spm_unit("heat_expense_included_in_rent", period),
            spm_unit("receives_housing_assistance", period)
            | spm_unit.household("is_in_public_housing", period),
            spm_unit.household("is_homeless", period),
        )
    previous = spm_unit("heating_type", prior).decode_to_str()
    reported = _entered(spm_unit, "heating_type", prior, unknown=False)
    fuel = where(known & reported & (previous != "UNSPECIFIED"), previous, current)
    # Match the prior bill to the effective fuel even when the fuel itself
    # was omitted. A shared array's zero is not evidence of free heating.
    direct = spm_unit("has_heating_expense", period) & (fuel == current)
    for kind, bill in (
        ("ELECTRICITY", "pre_subsidy_electricity_expense"),
        ("NATURAL_GAS", "gas_expense"),
        ("FUEL_OIL", "fuel_oil_expense"),
        ("KEROSENE", "fuel_oil_expense"),
        ("PROPANE", "bottled_gas_expense"),
        ("WOOD", "wood_expense"),
        ("COAL", "coal_expense"),
    ):
        billed = _entered(spm_unit, bill, prior, unknown=False)
        direct = where(
            known & billed & (fuel == kind), spm_unit(bill, prior) > 0, direct
        )
    for name in ("heating_expense", "has_heating_expense"):
        entered = _entered(spm_unit, name, prior, unknown=False)
        direct = where(known & entered, spm_unit(name, prior) > 0, direct)
    included = fact("heat_expense_included_in_rent")
    subsidy = fact("receives_housing_assistance") | fact(
        "is_in_public_housing", household
    )
    return fuel, direct, included, subsidy, fact("is_homeless", household)


class va_eap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Virginia EAP fuel assistance"
    documentation = (
        "Virginia household with at least one citizen or qualified alien member "
        "that is income eligible, heats with electricity, natural gas, oil, "
        "kerosene, propane, wood or coal, and pays for heat directly or through "
        "rent. Subsidized households whose heat is included in rent and homeless "
        "households are ineligible. heating_type is a required input: an "
        "unspecified fuel is ineligible, including when heat is included in "
        "rent. Licensed facilities, group homes, one-room occupants and the "
        "excess-usage-only subsidized arrangement have no inputs and are not "
        "modeled. Under A.9, B.5 and D.1 use reported housing at application "
        "when last fall is known, with benefit-year proxies for missing facts. "
        "From benefit year 2018 a home entered as living outside Virginia the "
        "year before gets no fuel assistance (B.8.a). A home that moved to "
        "Virginia before it applied enters Virginia for that year. "
        "There is no asset test."
    )
    reference = (
        # PDF pages 25-27, 31, 50
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=25",
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=8",
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter680/section20/",
        # PDF pages 1-2
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/403-errors/FUEL-ASSISTANCE-APPLICATION.pdf#page=1",
    )
    defined_for = StateCode.VA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.eap.eligibility
        # Manual B.7: household members must be citizens or qualified aliens.
        has_eligible_member = spm_unit("va_eap_household_size", period) > 0
        income_eligible = spm_unit("va_eap_income_eligible", period)
        # Manual B.5.c.1.a: "The primary fuel will be one of the following:
        # electricity, oil, kerosene, natural gas, LP gas, wood, or coal."
        known = spm_unit("va_eap_last_fall_known", period)
        fuel, direct, heat_in_rent, subsidized, homeless = _application_housing(
            spm_unit, period, known
        )
        eligible_fuel = np.isin(fuel, p.heating_types)
        # D.1.c allows indirect expense through rent. B.5.c.2 excludes
        # subsidized heat in rent and homelessness, but B.5.c.1.c allows
        # a subsidized tenant who pays a separate bill.
        pays_for_heat = direct | heat_in_rent
        # A.9 and B.8.a apply from the fall 2017 application period.
        lived_elsewhere = spm_unit.filled_array(False)
        if period.start.year >= 2018:
            lived_elsewhere = va_eap_lived_elsewhere_last_fall(spm_unit, period)
        return (
            has_eligible_member
            & ~lived_elsewhere
            & income_eligible
            & eligible_fuel
            & pays_for_heat
            & ~(heat_in_rent & subsidized)
            & ~homeless
        )
