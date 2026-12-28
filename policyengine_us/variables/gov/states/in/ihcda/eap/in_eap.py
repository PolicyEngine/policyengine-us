from policyengine_us.model_api import *


def pays_largest_bill(spm_unit, payer, bill):
    """Return the one paying SPM unit with the residence's largest bill.

    A tie goes to the unit that comes first in the simulation's person order.
    """
    person = spm_unit.members
    amount = spm_unit.project(where(payer, bill, -np.inf))
    tied = spm_unit.project(payer) & (amount == person.household.max(amount))
    order = np.arange(person.count)
    return spm_unit.any(person.get_rank(person.household, order, condition=tied) == 0)


class in_eap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Indiana EAP regular heating assistance"
    documentation = (
        "Verified for FY2026 and FY2027. FY2021 to FY2025 use the points and "
        "electric payments of the manual for each program year. FY2020 uses the "
        "FY2021 values. Indiana's state plan for FY2020 prints three figures that the "
        "points decide, and all three agree with them: 4 points for a member at risk, "
        "at least $275 and at most $1,150, which includes $400 of crisis aid. The plan "
        "prints no other points, and it announces a revision of the matrix for FY2021. "
        "The rules for FY2015 to FY2019 have not been checked: those years use the "
        "FY2025 values and are unverified historical estimates."
    )
    defined_for = "in_eap_eligible"
    reference = (
        # Section 8.11 (page 77) benefit formula, Sections 8.3-8.7 (pages 69-73) points
        # and electric payment, Section 8.8 (pages 73-75), Sections 8.12-8.13 (pages
        # 77-78), Section 1.1 (page 10), Section 3.2 (page 23), Section 3.4 (pages
        # 26-27), Section 4.7 (pages 32-33) and Section 6 (page 47).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=77",
        # Section 8.11 (page 71), Sections 8.3-8.7 (pages 64-68), Section 8.8 (pages
        # 68-70), Sections 8.12-8.13 (pages 72-73), Section 1.1 (page 10), Section 3.2
        # (page 21), Section 3.4 (pages 23-25), Section 4.7 (pages 30-32) and Section 6
        # (page 43).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=71",
        # Section 2.3 (page 8), Section 2.6 (page 9), Section 4.12 (page 14) and Section
        # 16.1 (page 34).
        "https://liheapch.ncat.org/sites/default/files/webfiles/docs/IN_Plan_2020.pdf#page=8",
        # Sections 8.3-8.7 (pages 58-61) and Section 8.11 (page 63).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2021.pdf#page=58",
        # Sections 8.3-8.7 (pages 59-63) and Section 8.11 (page 65).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2022.pdf#page=59",
        # Sections 8.3-8.7 (pages 62-65) and Section 8.11 (page 67).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2023-version-1.0-no-cover.pdf#page=62",
        # Sections 8.3-8.7 (pages 64-67) and Section 8.11 (pages 70-71).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2024-version-1.0.pdf#page=64",
        # Sections 8.3-8.7 (pages 62-65).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=62",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].ihcda.eap
        person = spm_unit.members
        smi_amount = spm_unit("in_eap_smi", period)
        # Sections 6 and 8.3 place a household in an income band using the most recent
        # three months of income, so annual amounts are scaled to that period.
        months_share = p.income.calculation_months / MONTHS_IN_YEAR
        calculation_income = spm_unit("in_eap_income", period) * months_share
        low = calculation_income <= np.floor(
            smi_amount * p.benefit.income.lower_rate * months_share
        )
        middle = calculation_income <= np.floor(
            smi_amount * p.benefit.income.middle_rate * months_share
        )
        # The shared tenant flag identifies all utilities included in rent, so Section
        # 4.7 places both heat and electricity in rent for that household. It does not
        # identify electricity alone included in rent while heat is billed separately;
        # that mixed arrangement remains unsupported without an electricity-specific
        # input.
        electric_in_rent = ~spm_unit.household("tenant_pays_utilities", period)
        heat_in_rent = (
            spm_unit("heat_expense_included_in_rent", period) | electric_in_rent
        )
        rent_paid = (
            add(spm_unit, period, ["rent"])
            >= p.eligibility.minimum_monthly_rent * MONTHS_IN_YEAR
        )
        fuel = spm_unit("heating_type", period)
        fuel_points = p.benefit.fuel_points[fuel]
        heating_expense = spm_unit("heating_expense", period)
        heating_bill = heating_expense > 0
        # The fuels that receive the heating award are listed separately from the
        # fuel points: the PY2024-25 matrix gave natural gas and electric heat zero
        # fuel points but still paid the award on the income and dwelling points.
        award_fuel = np.isin(fuel.decode_to_str(), p.benefit.heating_award_fuels)
        heating_burden = where(heat_in_rent, rent_paid, heating_bill & award_fuel)
        # Everyone in the residence is one household (Section 3.2), and a household
        # gets one heating award and one electric payment (Section 8.11). Each goes to
        # the SPM unit that pays the largest bill for it. For heat, a unit with a bill
        # comes before a unit whose heat is in its rent. Units that stand alone, as in
        # in_eap_household_size, have awards of their own.
        separate = spm_unit("in_eap_separate_household", period)
        eligible = spm_unit("in_eap_eligible", period)
        pays_heating = eligible & heating_burden
        gets_heating = where(
            separate,
            pays_heating,
            pays_largest_bill(
                spm_unit, pays_heating, where(heat_in_rent, 0, heating_expense)
            ),
        )
        # Section 8.3 gives a household with heat in its rent the lowest income points from
        # PY2025 on. From PY2020 to PY2024 its income band decides, as for everyone else.
        fixed_points = heat_in_rent & p.benefit.income.heat_in_rent_fixed
        income_points = select(
            [fixed_points, low, middle],
            [
                p.benefit.income.higher_points,
                p.benefit.income.lower_points,
                p.benefit.income.middle_points,
            ],
            default=p.benefit.income.higher_points,
        )
        dwelling = spm_unit("in_eap_dwelling_type", period)
        # The residence has one dwelling type. An omitted type reads as single-family,
        # which has the most points, so another type reported by any unit decides.
        reported_points = p.benefit.dwelling_points[dwelling]
        residence_points = spm_unit.household.min(spm_unit.project(reported_points))
        dwelling_points = where(separate, reported_points, residence_points)
        # Section 8.4 awards zero dwelling points whenever heat is included in rent. Section
        # 8.5 awards zero fuel points too, from PY2022 on.
        dwelling_points = where(heat_in_rent, 0, dwelling_points)
        zero_fuel = heat_in_rent & p.benefit.heat_in_rent_zero_fuel
        fuel_points = where(zero_fuel, 0, fuel_points)
        age = person("age", period)
        # Reuse available benefit-receipt evidence. Doctor certification with a pending
        # SSA claim, vocational rehabilitation and black-lung receipt lack exact inputs.
        # Disability with Medicaid receipt approximates the specified Medicaid pathways.
        # Section 3.4 asks which benefits the member receives. The application month is
        # not an input, so SSI in any month counts.
        disability = (
            any_month(person, period, ["ssi", "receives_ssi"])
            | (person("social_security_disability", period) > 0)
            | (person("is_disabled", period) & person("receives_medicaid", period))
        )
        vulnerable_person = (
            (age >= p.benefit.vulnerability.elderly_age)
            | (age <= p.benefit.vulnerability.young_child_age_limit)
            | disability
            | person("is_veteran", period)
            | person("is_military", period)
            | (
                (person("current_pregnancies", period) > 0)
                & p.eligibility.unborn_child_counted
            )
        )
        vulnerable_member = (
            person("in_eap_household_member", period) & vulnerable_person
        )
        vulnerable = where(
            separate,
            spm_unit.any(vulnerable_member),
            spm_unit.household.any(vulnerable_member),
        )
        points = (
            income_points
            + dwelling_points
            + fuel_points
            + vulnerable * p.benefit.vulnerability.points
        )
        heating = points * p.benefit.amount_per_point * gets_heating
        # Section 8.7 expressly treats this winter electric allowance as supporting the
        # heating system. Section 8.11 denies it when there is no electric utility service.
        electricity_expense = spm_unit("pre_subsidy_electricity_expense", period)
        electric_bill = (electricity_expense > 0) | (
            (fuel == fuel.possible_values.ELECTRICITY) & heating_bill
        )
        electric_burden = where(electric_in_rent, rent_paid, electric_bill)
        pays_electric = eligible & electric_burden
        gets_electric = where(
            separate,
            pays_electric,
            pays_largest_bill(spm_unit, pays_electric, electricity_expense),
        )
        electric = (
            select(
                [electric_in_rent, low, middle],
                [
                    p.benefit.electricity.higher_income,
                    p.benefit.electricity.lower_income,
                    p.benefit.electricity.middle_income,
                ],
                default=p.benefit.electricity.higher_income,
            )
            * gets_electric
        )
        # Regular awards can create credits and are not capped at the current bill.
        # Existing credit balances, account coding/ownership, unsafe or broken equipment,
        # prior awards and discretionary supplements are not identified by current inputs.
        # Excludes all crisis, cooling, weatherization and equipment payments.
        return heating + electric
