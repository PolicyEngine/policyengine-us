from policyengine_us.model_api import *


def survivor_fact(population, name, period):
    """Carry each claimant's own last answer, including false and zero."""
    value = population(name, period)
    simulation = population.simulation
    holder = simulation.get_holder(name)
    branch = simulation.branch_name
    years = sorted(
        (p for p in holder.get_input_periods(branch) if p.start <= period.start),
        key=lambda p: p.start,
        reverse=True,
    )
    if len(years) < 2 or any(p.unit != YEAR or p.size != 1 for p in years):
        return value

    # Core fills omitted rows with false or zero. Only a household situation
    # distinguishes those rows from actual answers. Arrays replace every row.
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(population.entity.plural, {})
    if not rows or population.count % len(rows):
        return value
    default = getattr(simulation, "_ltss_builder_default_period", None) or period
    replacements = getattr(holder, "_ltss_set_inputs", ())
    missing = np.ones(population.count, dtype=bool)
    for year in years:
        if year != years[0]:
            value = where(missing, population(name, year), value)
        if (branch, year) in replacements:
            break
        answered = []
        for row in rows.values():
            entry = row.get(name)
            if not isinstance(entry, dict):
                entry = {default: entry}
            answered.append(
                any(v is not None and to_period(k) == year for k, v in entry.items())
            )
        if not any(answered):
            break
        missing &= ~np.resize(answered, population.count)
        if not missing.any():
            break
    return value


def qualifies_as_survivor(person, period, assessment_age, threshold):
    # WAC 458-16A-130(2)(d) and (4)(a): a survivor continues the exemption on a
    # home they own and occupy. Paying the property tax alone doesn't show that.
    tax_unit = person.tax_unit.reference_entity
    owner_occupant = tax_unit.project(
        survivor_fact(tax_unit, "wa_pte_owner_occupant", period)
    )
    death = survivor_fact(person, "wa_pte_partner_death_year", period)
    recipient = survivor_fact(person, "wa_pte_late_partner_received_exemption", period)
    years_since_death = period.last_year.start.year - death
    return (
        owner_occupant
        & recipient
        & (death > 0)
        & (years_since_death >= 0)
        & np.isfinite(assessment_age)
        & (assessment_age - years_since_death >= threshold)
    )


def collection_year_fact(person, name, period):
    return person(name, period)


def qualifies_by_disability(person, period, veteran_rules, read=collection_year_fact):
    # `read` returns a person's fact for the collection year `period`. The
    # reported tier passes its own, which infers facts from the assessment year.
    # RCW 84.36.381(3)(a)(i) requires retirement from regular gainful
    # employment due to disability at filing, not generic disability.
    retired_due_to_disability = read(person, "wa_pte_retired_due_to_disability", period)
    # RCW 84.36.381(3)(a)(ii): a veteran entitled to and receiving VA
    # compensation at a combined service-connected evaluation rating of at
    # least the threshold, or at a total disability rating for a
    # service-connected disability. A 100 percent evaluation is a total
    # rating (38 CFR 3.340(a)(2)).
    veteran = read(person, "is_veteran", period)
    compensated = read(person, "wa_pte_receives_va_disability_compensation", period)
    rating = read(person, "wa_pte_va_service_connected_rating", period)
    total_rating = read(person, "wa_pte_va_total_disability_rating", period) | (
        rating >= 1
    )
    qualifying_rating = total_rating | (
        rating >= veteran_rules.combined_rating_threshold
    )
    rated_veteran = compensated & qualifying_rating
    # Before collection year 2016 the veteran pathway was a disability
    # wholly service-connected and meeting 42 U.S.C. 423(d)(1)(A); see
    # wa_pte_wholly_service_connected_disability for its default.
    earlier_veteran = read(person, "wa_pte_wholly_service_connected_disability", period)
    veteran_pathway = veteran & where(
        veteran_rules.rating_requirement_in_effect, rated_veteran, earlier_veteran
    )
    return retired_due_to_disability | veteran_pathway


class wa_pte_categorical_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Categorically eligible for the Washington Senior Citizens and Disabled Persons Property Tax Exemption"
    documentation = (
        "The period is the property tax collection year. Interpret annual age "
        "as age attained by December 31 of that year. RCW 84.36.381 requires "
        "age 61 by December 31 of the preceding filing year, so the senior "
        "pathway compares collection-year age with 62."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-130",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dor.property_tax_exemption.senior_disabled
        # RCW 84.36.381(3)(a)(i): age 61 at filing-year end corresponds to
        # age 62 at collection-year end.
        age = person("age", period)
        senior = age >= p.age_threshold
        survivor = qualifies_as_survivor(
            person, period, age - 1, p.survivor_age_threshold
        )
        return senior | survivor | qualifies_by_disability(person, period, p.veteran)
