from policyengine_us.model_api import *


class co_leap_heating_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Colorado LEAP estimated heating cost"
    defined_for = StateCode.CO
    reference = (
        # PDF pages 5-6, 39-40, 78-79, 101
        "https://drive.google.com/file/d/1Mi5cX6cmtm9u0hX1GkMFpg7M-bIzjg3J/view#page=5",
        # PDF pages 1-2, 5-6
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/CO_BenefitMatrix_Heat-Crisis_2026.pdf#page=1",
        "https://liheapch.acf.gov/docs/2027/state-plans/CO_Plan_2027.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.cdhs.leap.payment
        dwelling = spm_unit("co_leap_dwelling_type", period)
        fuel = spm_unit("heating_type", period)
        fuels = fuel.possible_values
        included = spm_unit("heat_expense_included_in_rent", period)
        bottles = spm_unit("co_leap_uses_propane_bottles", period)
        gathered = spm_unit("co_leap_gathers_own_wood", period)
        # Existing annual expense proxies the covered heating-season bill.
        # It cannot identify actual prior November-April history.
        # Explicit zero does not trigger a missing-history flat rate.
        expense = max_(spm_unit("heating_expense", period), 0)
        # Inference: no Colorado source lists solar heat. A solar home is
        # treated as electric for its bill and heat in rent: heating_expense
        # reads its electric bill, and it takes the electric share and the
        # electric rent standard. Neither flat-rate chart prints a solar
        # column, so a solar home has no flat rate.
        electric = (fuel == fuels.ELECTRICITY) | (fuel == fuels.SOLAR)
        propane = fuel == fuels.PROPANE
        wood = fuel == fuels.WOOD
        # Fuel oil reads the rate column headed Fuel Oil/Kerosene (inference);
        # the rate tables also print a column headed Propane Fuel Oil. The
        # manual's Section 5 flat-rate chart heads that column
        # Coal/Fuel Oil/Kerosene.
        oil_kerosene_coal = (
            (fuel == fuels.FUEL_OIL) | (fuel == fuels.KEROSENE) | (fuel == fuels.COAL)
        )
        # Inference: Step C applies to every Step A cost basis (Step G), so
        # the electric rent standard and electric flat rate also take the
        # share.
        electric_share = where(electric, p.electric_heat_share[dwelling], 1)

        rent = p.heat_in_rent
        # Inference: the heat-in-rent chart has no wood-gathering column;
        # gathered wood included in rent uses the wood column.
        included_cost = select(
            [
                fuel == fuels.NATURAL_GAS,
                propane & bottles,
                propane,
                electric,
                wood,
                oil_kerosene_coal,
            ],
            [
                rent.natural_gas[dwelling],
                rent.propane_bottles[dwelling],
                rent.propane[dwelling],
                rent.electricity[dwelling],
                rent.wood[dwelling],
                rent.oil_kerosene_coal[dwelling],
            ],
            default=0,
        )

        # The manual prints two flat-rate charts. The LEAP 2026-2027 Rates
        # handout governs; the Section 5 chart still shows 2025-2026 values.
        # A fuel with no flat-rate column, including solar, has no flat rate.
        flat = p.flat_rate
        flat_cost = select(
            [
                fuel == fuels.NATURAL_GAS,
                propane & bottles,
                propane,
                fuel == fuels.ELECTRICITY,
                wood & gathered,
                wood,
                oil_kerosene_coal,
            ],
            [
                flat.natural_gas[dwelling],
                flat.propane_bottles[dwelling],
                flat.propane[dwelling],
                flat.electricity[dwelling],
                flat.wood_gathering[dwelling],
                flat.wood[dwelling],
                flat.oil_kerosene_coal[dwelling],
            ],
            default=0,
        )
        # An EHHC comes only from an approved vendor; otherwise the flat
        # rate applies (9 CCR 2503-7 3.750.1 and 3.758.47 Step A.2).
        # Inference: gathered wood has no vendor, so it always takes the
        # flat rate.
        vendor_cost = spm_unit("co_leap_vendor_heating_cost_available", period)
        uses_flat_rate = ~vendor_cost | (wood & gathered)
        direct_cost = where(uses_flat_rate, flat_cost, expense)
        # Unknown fuels have no supported rate and remain a gap.
        return where(included, included_cost, direct_cost) * electric_share
