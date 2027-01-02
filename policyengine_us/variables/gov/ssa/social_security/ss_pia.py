from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.social_security.ss_aime import _aime_from_records
from policyengine_us.tools.social_security.always_on import (
    FIRST_SUPPORTED_YEAR,
    LAST_PROJECTED_YEAR,
    basic_amounts,
    cohort_formula,
    counted_birth_years,
    whole_dollar_aime,
    worker_eligibility_years,
)


class ss_pia(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Primary Insurance Amount (PIA)"
    documentation = (
        "Monthly basic amount for a retired worker: the formula of the year "
        "in which the worker turns 62, then every cost-of-living increase "
        "first paid by the end of the year asked for. An entered year of "
        "eligibility comes first, for the retirement record or shared by the "
        "worker's records. Otherwise it is the birth year plus 62, and "
        "a birthday entered as January 1 counts in the year before, as the "
        "law says. A worker younger than 62 "
        "gets the formula of the entered year of disability. Without one it is "
        "that of the year asked for, as for somebody whose disability "
        "or death makes them eligible in that year. A worker who turned "
        "62 before 1983 or a payment year before 1983 is unsupported. "
        "These cases retain the payment year scale without increases. "
        "Cost-of-living increases after "
        "the published ones follow the projected price index, which ends in "
        "2100, so later years get the amount of 2100."
    )
    unit = USD
    reference = (
        "https://www.ssa.gov/OACT/COLA/piaformula.html",
        "https://uscode.house.gov/us/usc/t42/s415/",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
    )

    def formula(person, period, parameters):
        year = min(period.start.year, LAST_PROJECTED_YEAR)
        aime = person("ss_aime", period)
        reduction = person("ss_wep_reduction", period)
        tree = person.simulation.tax_benefit_system.parameters
        eligibility_year = worker_eligibility_years(person, period, tree)
        supported = eligibility_year >= FIRST_SUPPORTED_YEAR
        claimed = supported & reported(person, "ss_claiming_age", period)
        if claimed.any():
            aime, reduction = _recomputed_aime(
                person,
                period,
                parameters,
                tree,
                aime,
                reduction,
                eligibility_year,
                year,
                claimed,
            )

        result = np.empty(len(aime))
        if not supported.all():
            # Preserve the legacy approximation, including fractional AIME.
            scale = parameters(period).gov.ssa.social_security.pia.formula_factors
            legacy = scale.calc(aime[~supported]) - reduction[~supported]
            result[~supported] = np.floor(legacy * 10) / 10
        if supported.any():
            result[supported] = basic_amounts(
                tree,
                whole_dollar_aime(aime[supported]),
                reduction[supported],
                np.minimum(eligibility_year[supported], year),
                year,
            )
        return result


def _recomputed_aime(
    person, period, parameters, tree, aime, reduction, eligible, year, claimed
):
    # 42 USC 415(f)(2), (4). Compare both PIAs in the January when each
    # year's earnings first count. A rejected year stays in the next average.
    age = person("ss_claiming_age", period)
    entered = person("social_security_retirement_entitlement_year", period)
    inferred = counted_birth_years(person, period) + age
    entitlement_month = person("social_security_retirement_entitlement_month", period)
    birth_month = person("social_security_birth_month", period)
    birth_day = person("social_security_birth_day", period)
    january_first = (birth_month == 1) & (birth_day == 1)
    minimum_age = parameters(period).gov.ssa.social_security.minimum_retirement_age
    # RS 00201.001 requires the minimum age throughout the month. At
    # later ages attainment is the day before the birthday (GN 00302.400).
    first_month = where(
        age == minimum_age,
        birth_month + (birth_day > 2),
        birth_month - (birth_day == 1),
    )
    # January 1 already counts in the preceding year. December 3-31
    # at minimum age must roll over even without an entered month.
    month_entered = reported(
        person, "social_security_retirement_entitlement_month", period
    )
    inferred = inferred + (
        (first_month > 12)
        | (january_first & ((age == minimum_age) | (entitlement_month != 12)))
        | (
            month_entered
            & (entitlement_month > 0)
            & (birth_day > 0)
            & (entitlement_month < first_month)
        )
    )
    claim = where(entered > 0, entered, inferred)
    applies = (
        claimed
        & (claim >= eligible)
        & (claim < year)
        & (age == np.floor(age))
        & (person("ss_aime_input", period) == 0)
        & ~reported(person, "ss_aime", period)
    )
    if not applies.any():
        return aime, reduction

    years = range(int(claim[applies].min()), year)
    history = dict.fromkeys(years, 0)
    computed = _aime_from_records(person, period, parameters, history=history)
    # A reform may use a different earnings history.
    applies &= computed == aime
    history[year] = computed
    rates = _wep_rates(person, period, parameters, tree, eligible, applies, reduction)
    accepted = aime.copy()
    for start in years:
        accepted = where(applies & (claim == start), history[start], accepted)
        candidate = np.broadcast_to(history[start + 1], aime.shape)
        changed = applies & (claim <= start) & (candidate > accepted)
        if not changed.any():
            continue
        args = (eligible[changed], start + 1)
        old_reduction = _wep_at_aime(
            accepted[changed], rates[changed], reduction[changed]
        )
        new_reduction = _wep_at_aime(
            candidate[changed], rates[changed], reduction[changed]
        )
        old = basic_amounts(tree, accepted[changed], old_reduction, *args)
        new = basic_amounts(tree, candidate[changed], new_reduction, *args)
        minimum = tree.gov.ssa.social_security.pia.minimum_recomputation_increase(
            f"{start + 1}-01-01"
        )
        accepted[changed] = where(
            np.round(new - old, 1) >= minimum, candidate[changed], accepted[changed]
        )
    return accepted, _wep_at_aime(accepted, rates, reduction)


def _wep_at_aime(aime, rates, reduction):
    # 42 USC 415(a)(7). Each earlier AIME is at most the final AIME, so
    # capping its rate times AIME at the final reduction preserves both
    # the first bend point and the pension guarantee from ss_wep_reduction.
    return where(rates > 0, min_(reduction, rates * aime), reduction)


def _wep_rates(person, period, parameters, tree, eligible, applies, reduction):
    rates = np.zeros(len(eligible))
    affected = applies & (reduction > 0) & ~reported(person, "ss_wep_reduction", period)
    if affected.any():
        wep = parameters(period).gov.ssa.social_security.wep
        years = person("years_of_substantial_earnings", period)
        factor = wep.first_factor.calc(years)
        for cohort in np.unique(eligible[affected]):
            group = affected & (eligible == cohort)
            minimum = tree.gov.ssa.social_security.wep.eligibility_year_factor(
                f"{cohort}-01-01"
            )
            _, factors = cohort_formula(tree, int(cohort))
            rates[group] = max_(factors[0] - max_(minimum, factor[group]), 0)
    return rates
