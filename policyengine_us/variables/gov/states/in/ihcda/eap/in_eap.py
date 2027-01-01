from policyengine_us.model_api import *


def pays_largest_bill(spm_unit, payer, bill, *tie_rules):
    """Return the one paying SPM unit with the residence's largest bill.

    Among equal bills, the largest value of each tie rule in turn decides. Then the
    unit that comes first in the simulation's person order gets the same award.
    """
    person = spm_unit.members
    chosen = spm_unit.project(payer)
    for rule in (bill, *tie_rules):
        value = where(chosen, spm_unit.project(rule), -np.inf)
        chosen = chosen & (value == person.household.max(value))
    order = np.arange(person.count)
    return spm_unit.any(person.get_rank(person.household, order, condition=chosen) == 0)


class in_eap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Indiana EAP regular heating assistance"
    documentation = (
        "Verified for FY2026 and FY2027. FY2025 uses the PY2024-25 benefit "
        "matrix for the income points, electric payments and fuel points that "
        "differ from FY2026. PY2021, PY2022, PY2023 and PY2024 use their "
        "manuals' points and electric payments. Only years before PY2021 "
        "use unverified estimates."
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
        # Everyone in the residence is one household (Section 3.2), and a household
        # gets one heating award and one electric payment (Section 8.11). Each goes to
        # the SPM unit that pays the largest bill for it. For heat, a unit with a bill
        # comes before a unit whose heat is in its rent. In PY2021-25 even units
        # assessed separately share one award per utility (manuals, pp. 34,
        # 35, 37 and 37 for PY2021-24, PY2025 Section 3.2).
        separate = spm_unit("in_eap_separate_household", period)
        shared_awards = (
            p.eligibility.exclusions_apply and not p.eligibility.boarder_counted
        )
        # Unstated residents in different units could be roommates or
        # boarders. Keep the previous estimate for these unresolved homes
        # until resident type establishes whose income counts.
        multiple_units = spm_unit.nb_persons() < spm_unit.household.nb_persons()
        unresolved = separate & multiple_units & shared_awards
        kerosene = fuel == fuel.possible_values.KEROSENE
        award_fuel = award_fuel & ~(unresolved & kerosene)
        heating_burden = where(heat_in_rent, rent_paid, heating_bill & award_fuel)
        separate_awards = separate & (not shared_awards)
        eligible = spm_unit("in_eap_eligible", period)
        pays_heating = eligible & heating_burden
        income_points = select(
            [heat_in_rent & (not p.benefit.income_in_rent_by_band), low, middle],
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
        dwelling_points = where(separate_awards, reported_points, residence_points)
        # Section 8.4 awards zero dwelling points whenever heat is included in rent.
        dwelling_points = where(heat_in_rent, 0, dwelling_points)
        uncertain_fuel = (
            kerosene
            | (fuel == fuel.possible_values.UNSPECIFIED)
            | (fuel == fuel.possible_values.SOLAR)
        )
        fuel_points = where(
            heat_in_rent
            & ((not p.benefit.fuel_points_in_rent) | (unresolved & uncertain_fuel)),
            0,
            fuel_points,
        )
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
            | (np.floor(age) <= p.benefit.vulnerability.young_child_age_limit)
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
        # With equal bills, or heat in the rent of several units, the order of the people
        # must not change the award. Section 3.4 gives the vulnerability points once per
        # household and Section 3.2 counts every roommate's income, so a unit with a
        # vulnerable member comes first, then one with a costlier or reported fuel, then
        # one in a higher income band.
        tie_rules = (vulnerable, fuel_points, -(low * 1 + middle))
        gets_heating = where(
            separate_awards,
            pays_heating,
            pays_largest_bill(
                spm_unit,
                pays_heating,
                where(heat_in_rent, 0, heating_expense),
                *tie_rules,
            ),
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
            separate_awards,
            pays_electric,
            pays_largest_bill(spm_unit, pays_electric, electricity_expense, *tie_rules),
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
