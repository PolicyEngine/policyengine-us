from policyengine_us.model_api import *


class ne_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP regular heating assistance"
    documentation = (
        "Verified for FY2026 and FY2027; the FY2027 Guidance Document prints "
        "the FY2026 amounts again. Earlier years use model parameter "
        "backfilling and are unverified historical estimates. Later years "
        "carry the amounts forward until a new schedule is added."
    )
    defined_for = "ne_liheap_eligible"
    reference = (
        "https://dhhs.ne.gov/Documents/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document%202026.pdf#page=2",
        # FY2027 Heating Season Payment Table (Corn in the natural gas,
        # electricity and coal column)
        "https://dhhs.ne.gov/Guidance%20Docs/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.liheap
        income_ratio = spm_unit("ne_liheap_payment_fpg_ratio", period)
        fuel = spm_unit("heating_type", period)
        types = fuel.possible_values
        dwelling = spm_unit("ne_liheap_dwelling_type", period)
        multifamily = dwelling == dwelling.possible_values.MULTI_FAMILY
        # The FY2027 Guidance Document's Heating Season Payment Table (page 3)
        # lists Corn in the natural gas/electricity/coal column. heating_type
        # has no corn value, so a corn household reports OTHER and sets
        # ne_liheap_heats_with_corn. The multifamily column covers all fuel
        # types.
        corn = (fuel == types.OTHER) & spm_unit("ne_liheap_heats_with_corn", period)
        # Limitation: an eligible single-family household whose heating_type
        # is UNSPECIFIED, SOLAR or NONE, or OTHER without corn, is paid $0;
        # there is no fallback fuel. This includes a heat-in-rent renter who
        # leaves heating_type at its UNSPECIFIED default and omits the
        # dwelling type, which defaults to single-family.
        # No FY2026 supplemental heating amount has been verified.
        return select(
            [
                multifamily,
                (fuel == types.FUEL_OIL) | (fuel == types.KEROSENE),
                fuel == types.WOOD,
                fuel == types.PROPANE,
                (fuel == types.NATURAL_GAS)
                | (fuel == types.ELECTRICITY)
                | (fuel == types.COAL)
                | corn,
            ],
            [
                p.payment.multifamily.calc(income_ratio, right=True),
                p.payment.oil.calc(income_ratio, right=True),
                p.payment.wood.calc(income_ratio, right=True),
                p.payment.propane.calc(income_ratio, right=True),
                p.payment.utility.calc(income_ratio, right=True),
            ],
            default=0,
        )
