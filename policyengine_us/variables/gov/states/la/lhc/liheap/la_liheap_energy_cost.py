from policyengine_us.model_api import *


class la_liheap_energy_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Louisiana LIHEAP total energy cost"
    documentation = (
        "Annual residential energy bills from all vendors, less the HUD "
        "utility allowance unless the applicant is exempt (a counted elderly "
        "member if unknown), plus the heating and cooling cost included in "
        "the rent. Negative, without the cost included in the rent, when the "
        "allowance exceeds the vendor bills."
    )
    defined_for = StateCode.LA
    reference = (
        # PDF pages 37-40
        "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20REVISED%20January%201_%202024.pdf#page=37",
        "https://liheapch.acf.gov/docs/2026/state-plans/LA_Plan_2026.pdf#page=9",
        # PDF pages 41-47, 101
        "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=41",
        # PDF pages 9, 11
        "https://liheapch.acf.gov/docs/2027/state-plans/LA_Plan_2027.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.la.lhc.liheap
        vendor_bills = add(spm_unit, period, p.payment.energy_cost_sources)
        subsidized = spm_unit("receives_housing_assistance", period) | (
            spm_unit.household("is_in_public_housing", period)
        )
        person = spm_unit.members
        applicant = person("is_la_liheap_applicant", period)
        identified = spm_unit.sum(applicant) == 1
        older = person("is_citizen_or_legal_immigrant", period) & (
            person("age", period) >= p.elderly_age
        )
        elderly = where(
            identified, spm_unit.any(applicant & older), spm_unit.any(older)
        )
        # Vendor energy costs - utility allowance = TEC; a negative TEC is not
        # eligible (April 2026 guide, Section 4.1 C.2), and "households
        # receiving a utility allowance greater than the utility bill are not
        # eligible" (FY2027 plan items 2.3 and 3.3). The shared
        # hud_utility_allowance has no Louisiana schedule, so the allowance is
        # zero unless supplied. A supplied allowance should cover only the
        # heating and cooling utilities (Section 4.1 C.1), not water, sewer or
        # trash.
        allowance = spm_unit.household("hud_utility_allowance", period)
        vendor_cost = where(
            subsidized & ~elderly, vendor_bills - allowance, vendor_bills
        )
        # A renter whose heating and cooling costs are included in the rent is
        # vulnerable, and the landlord states the rental unit's monthly heating
        # and cooling cost on the Landlord Verification Form (Section 3.6 E.1
        # and Appendix L). "Any energy (or fuel) costs incurred to heat or cool
        # a home" count toward the total energy cost (Section 4.1). The cost
        # included in the rent is added after the allowance, so it cannot
        # offset an allowance that exceeds the vendor bills.
        in_rent = spm_unit("la_liheap_energy_cost_included_in_rent", period)
        return where(vendor_cost < 0, vendor_cost, vendor_cost + in_rent)
