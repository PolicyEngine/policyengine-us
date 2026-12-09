from policyengine_us.model_api import *


class nh_fap_heating_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "New Hampshire FAP annual heating cost using actual or estimated cost"
    reference = (
        # PDF pages 17-18,25-26,31,34,71,76-77.
        "https://www.energy.nh.gov/sites/g/files/ehbemt551/files/inline-documents/sonh/fuel-assistance-program-procedures-manual.pdf#page=17",
        # FY2027 plan, item 2.5.
        "https://liheapch.acf.gov/docs/2027/state-plans/NH_Plan_2027.pdf#page=9",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.doe.fap.heating_cost
        # The FY2027 plan (item 2.5) estimates the cost from "dwelling type,
        # number of rooms, heating degree days, and fuel type". Page 17 of the
        # PY2027 manual counts every room except hallways, unfinished
        # basements, garages, attics and closets, and the application (page 71)
        # asks for bedrooms, bathrooms, kitchen, living room and dining room.
        # A reported room count is used as entered.
        reported_rooms = spm_unit.household("rooms", period)
        # Without a reported room count, bedrooms stand in for rooms, which
        # understates rooms for most dwellings. A dwelling has at least one
        # room, so a studio or an unreported bedroom count gets the one-room
        # estimate. A homeless household has no dwelling to heat and keeps its
        # reported bedroom count.
        bedrooms = spm_unit.household("bedrooms", period)
        has_dwelling = ~spm_unit.household("is_homeless", period)
        bedroom_rooms = max_(bedrooms, where(has_dwelling, 1, 0))
        rooms = where(reported_rooms > 0, reported_rooms, bedroom_rooms)
        # The whole household's rooms approximate the SPM unit's dwelling.
        # Enter rooms net of rooms used only by a business, a renter or a
        # foster individual (pages 25-26, 31 and 34); the bedroom fallback
        # cannot remove them.
        dwelling = spm_unit("nh_fap_dwelling_type", period)
        county = spm_unit.household("county_str", period)
        # Preserve the existing county input's geographic fallback. Explicit
        # unknown/non-NH counties cannot establish an estimated heating cost.
        county_key = where(
            np.isin(county, list(p.heating_degree_days._children)),
            county,
            "UNAVAILABLE",
        )
        fuel = spm_unit("heating_type", period).decode_to_str()
        fuel_key = where(
            np.isin(fuel, list(p.fuel_cost_per_mbtu._children)),
            fuel,
            "UNAVAILABLE",
        )
        # WOOD approximates cordwood; pellets and bio-bricks cannot be
        # distinguished with the existing heating type input. Winter blend, a
        # heating-oil blend, is entered as FUEL_OIL or KEROSENE, so its own
        # page 77 cost per MBTU is not used. An unsupported county or fuel
        # gives no estimate, whatever the room count.
        # The million divisor converts the heat-load quantity to MBTU.
        # These inputs are the PY2027 manual's. The FY2026 plan (item 2.5)
        # estimates the cost from "a heating cost table using dwelling type,
        # number of rooms, heating degree days, and fuel type", but the PY26
        # tables are not published, so period 2026 uses the PY2027 inputs.
        estimated_cost = (
            p.dwelling_factor[dwelling]
            * rooms
            * p.heating_degree_days[county_key]
            / 1_000_000
            * p.fuel_cost_per_mbtu[fuel_key]
            / p.fuel_efficiency[fuel_key]
        )
        actual_cost = max_(spm_unit("heating_expense", period), 0)
        # The schedule is monotonic in cost, so the higher cost yields the
        # better of the actual-cost and design-heat-load determinations.
        return max_(actual_cost, estimated_cost)
