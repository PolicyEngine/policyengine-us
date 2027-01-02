from policyengine_us.model_api import *


class la_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Louisiana LIHEAP regular cooling eligibility"
    defined_for = StateCode.LA
    reference = (
        # PDF pages 33, 41-43, 46-47
        "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=33",
        # PDF pages 11-12
        "https://liheapch.acf.gov/docs/2026/state-plans/LA_Plan_2026.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("la_liheap_household_size", period)
        income_eligible = spm_unit("la_liheap_income_eligible", period)
        # Vulnerability: responsibility for heating and cooling costs, or energy
        # costs included in the rent (Section 3.6 E; plan section 3.3).
        # An electric bill shows that responsibility without a separate cooling
        # cost (Section 3.6 E.1, page 41).
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        # As for heating, a subsidized household needs a positive total energy
        # cost: a cooling utility allowance greater than the bill makes it
        # ineligible (Section 4.1 C.1), and an allowance equal to the bill
        # leaves no excess energy charge (Section 3.6 E.1).
        subsidized = spm_unit("receives_housing_assistance", period) | (
            spm_unit.household("is_in_public_housing", period)
        )
        # hud_utility_allowance has no Louisiana schedule and is zero unless
        # supplied. Without one, a subsidized household's bill may be covered by
        # an allowance that the model does not know, so it does not count alone.
        # Section 4.1 C.1 (page 46) compares the allowance with the bill of the
        # same utility, so other fuel bills do not help to pass. It exempts
        # applicants aged 60 or older. Without a unique applicant,
        # when a counted member is 60 or older and another adult is younger,
        # the bill does not count alone (issue 13431). An older member whose
        # immigration status is not eligible cannot give the exemption, so the
        # allowance is compared with the bill there.
        p = parameters(period).gov.states.la.lhc.liheap
        person = spm_unit.members
        age = person("age", period)
        applicant = person("is_la_liheap_applicant", period)
        identified = spm_unit.sum(applicant) == 1
        older = person("is_citizen_or_legal_immigrant", period) & (age >= p.elderly_age)
        younger_adult = spm_unit.any(person("is_adult", period) & (age < p.elderly_age))
        bill = spm_unit("pre_subsidy_electricity_expense", period)
        allowance = spm_unit.household("hud_utility_allowance", period)
        passes_allowance_test = where(
            identified,
            spm_unit.any(applicant & older) | (allowance < bill),
            where(spm_unit.any(older), ~younger_adult, allowance < bill),
        )
        # A reported current cost, already net of the allowance, goes before the
        # yearly figures. It speaks for the electric bill if no other fuel is billed.
        current = spm_unit("la_liheap_current_monthly_energy_cost", period)
        # Energy in the rent is part of the current cost, but not of that bill.
        in_rent = spm_unit("heat_expense_included_in_rent", period) | (
            spm_unit("la_liheap_energy_cost_included_in_rent", period) > 0
        )
        only_electric = ~in_rent & (
            add(spm_unit, period, p.payment.energy_cost_sources) <= bill
        )
        exceeds_allowance = where(
            (current >= 0) & only_electric,
            current > 0,
            (allowance > 0) & passes_allowance_test,
        )
        pays_electric_bill = (bill > 0) & (~subsidized | exceeds_allowance)
        responsible = (
            spm_unit("has_cooling_expense", period)
            | pays_electric_bill
            | utilities_in_rent
        )
        # The current cost also replaces the yearly estimate in la_liheap_matrix_amount.
        energy_cost = where(
            current >= 0, current, spm_unit("la_liheap_energy_cost", period)
        )
        energy_cost_eligible = ~subsidized | (energy_cost > 0)
        # The cooling requirements name no heating fuel (Section 3.6), so
        # heating_type, including UNSPECIFIED, does not affect eligibility.
        return (size > 0) & income_eligible & responsible & energy_cost_eligible
