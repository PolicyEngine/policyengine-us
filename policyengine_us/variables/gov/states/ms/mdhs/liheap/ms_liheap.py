from policyengine_us.model_api import *


class ms_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Mississippi LIHEAP regular energy assistance"
    documentation = (
        "Regular assistance with the main heating fuel bill and, for homes not "
        "heated by electricity, the electric bill, and energy included in the "
        "rent. Verified for FY2026 and FY2027. Earlier years use model "
        "parameter backfilling and are unverified historical estimates."
    )
    defined_for = "ms_liheap_eligible"
    reference = (
        # Rule 6.4 A-B (page 24), energy included in the rent; Rule 7.4 A
        # (page 36); Rule 7.8 A-D (page 39); and the Appendix benefit matrix
        # (pages 59-64).
        # PDF pages 24, 36, 39, 59-64
        "https://www.sos.ms.gov/adminsearch/ACCode/00000693c.pdf#page=24",
        # FY2027 benefit matrix, Revision 1. PDF pages 49-52
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/FY-2027-LIHEAP-State-Plan-Final-Unmarked.pdf#page=49",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.mdhs.liheap
        size = spm_unit("ms_liheap_household_size", period)
        income = spm_unit("ms_liheap_income", period)
        # Rule 7.8 A pays from the attached matrix (manual PDF pages 59-64). The
        # income bands are encoded as published: the FY2026 matrix prints a
        # $31,313 fifth-band top for size 3, a $35,325 second-band top for size
        # 10, five bands for size 8 and four for size 12. The FY2027 matrix
        # (state plan PDF pages 49-52) prints seven bands for size 1 and three to
        # six for the other sizes.
        band = 0
        for table_size in range(1, int(p.maximum_table_size) + 1):
            band = where(
                size == table_size,
                p.income_bands[str(table_size)].calc(income, right=True),
                band,
            )
        fuel = spm_unit("heating_type", period)
        types = fuel.possible_values
        reductions = max_(band - 1, 0)
        # Each column steps down by a fixed amount per income band, so a
        # first-band cap and a reduction per fuel reproduce the published cells.
        # The one exception is propane at size 16, band 4: the FY2026 matrix
        # prints $350; encoded as published. The FY2027 matrix prints three
        # bands for size 16, so the exception does not arise.
        fuel_cap = p.maximum_payment[fuel] - reductions * p.payment_reduction[fuel]
        exception = (
            (fuel == types.PROPANE)
            & (size == p.propane_exception_household_size)
            & (band == p.propane_exception_income_band)
        )
        fuel_cap = where(exception, p.propane_exception_amount, fuel_cap)
        # Rule 7.4 A pays the amount of the bill and Rule 7.8 C caps it by energy
        # type. Annual expenses approximate the bills presented during the program
        # year; prior awards, per-delivery propane limits, and prepaid-account
        # rules are not represented.
        heating_payment = min_(fuel_cap, max_(spm_unit("heating_expense", period), 0))
        # Rule 7.8 D: a total electric household receives the Total Electric
        # column, which is its fuel cap above. "All other households may receive
        # a total of the electric column and the main heating source column that
        # is used." The two caps together never exceed the Maximum Benefit column,
        # which equals the propane and electric columns combined. heating_type
        # ELECTRICITY stands for a total electric household. SOLAR and NONE have
        # no fuel column in the matrix, so they receive the electric column only.
        # An unspecified fuel is paid only when heat is included in rent.
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        receives_electric_column = (fuel != types.ELECTRICITY) & (
            (fuel != types.UNSPECIFIED) | heat_in_rent
        )
        electric_cap = (
            p.electric_maximum_payment - reductions * p.electric_payment_reduction
        )
        electricity = max_(spm_unit("pre_subsidy_electricity_expense", period), 0)
        electric_payment = where(
            receives_electric_column, min_(electric_cap, electricity), 0
        )
        bill_payment = heating_payment + electric_payment
        # Energy included in the rent, Rule 6.4 (manual PDF page 24). Rule 6.4 A
        # pays "all energy-related costs" itemized in the lease agreement or the
        # Landlord Verification Form. Rule 6.4 B: when no amount is stated, "the
        # LIHEAP program will pay $100 per intake until the amount of the
        # benefit matrix has been met". The matrix amount is the Rule 7.8 D
        # total for the household's fuel: the Total Electric column for a total
        # electric household, otherwise the main heating fuel column plus the
        # Electric column. An unspecified fuel has no fuel column, so it is
        # capped at the Electric column. The in-rent payment fills the room the
        # household's own bills leave under that amount.
        # Rule 7.8 C (page 39): "A client cannot exceed their cap by energy
        # type." A household that names a heating fuel and pays its own
        # electric bill has its electricity billed apart from the rent, so the
        # energy in the rent is the heating fuel. Its in-rent payment fills only
        # the room left in that fuel's column. SOLAR and NONE have no fuel
        # column, so such a household receives no in-rent payment.
        matrix_amount = where(
            fuel == types.ELECTRICITY, fuel_cap, fuel_cap + electric_cap
        )
        fuel_in_rent_only = (
            receives_electric_column & (fuel != types.UNSPECIFIED) & (electricity > 0)
        )
        rent_energy_room = where(
            fuel_in_rent_only,
            fuel_cap - heating_payment,
            matrix_amount - bill_payment,
        )
        itemized = max_(spm_unit("ms_liheap_rent_energy_charge", period), 0)
        intakes = max_(spm_unit("ms_liheap_rent_energy_intakes", period), 0)
        rent_energy_amount = where(
            itemized > 0, itemized, intakes * p.energy_in_rent_intake_payment
        )
        rent_energy_payment = where(
            heat_in_rent,
            min_(rent_energy_amount, max_(rent_energy_room, 0)),
            0,
        )
        if period.start.year >= 2026:
            subsidized = spm_unit(
                "receives_housing_assistance", period
            ) | spm_unit.household("is_in_public_housing", period)
            # Rule 6.1 A reserves landlord evidence for unsubsidized renters
            # in this model. Subsidized households get only their own bills paid.
            rent_energy_payment = where(subsidized, 0, rent_energy_payment)
            # With a separate heating fuel bill and no electric bill, treat
            # an itemized energy charge in the rent as electricity.
            electricity_in_rent = (
                ~heat_in_rent
                & ~subsidized
                & receives_electric_column
                & (heating_payment > 0)
                & (electricity == 0)
            )
            rent_energy_payment = where(
                electricity_in_rent, min_(electric_cap, itemized), rent_energy_payment
            )
        # FY2026 source gaps (sizes 11/15 and upper ranges for 10/18/20) and
        # sizes above 20 also return zero as coverage gaps, not legal
        # ineligibility. The FY2027 matrix has no gaps through size 20.
        # A household above its size's 60% SMI limit that qualifies only through
        # the federal 110% poverty floor (sizes 11 to 20) is paid from the last
        # printed band. The FY2027 matrix prints a $0 row above each size's top
        # ("Over $90,745.49 for HH of 18"); 42 U.S.C. 8624(b)(2)(B) keeps such a
        # household eligible, and no other payment amount is published for it.
        # From FY2027 this also pays sizes 18 and 20, where the FY2026 matrix
        # printed no band above 84,849 and 60,075.
        return where(band > 0, bill_payment + rent_energy_payment, 0)
