from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_disabled import (
    va_eap_disability_test,
    va_eap_disability_without_ssi,
    va_eap_october,
    va_eap_ssi,
)
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    state_fips_by_state_code,
)


# Entries that a source adds up.
SOURCE_PARTS = {
    "employment_income": ["employment_income_before_lsr"],
    "self_employment_income": ["self_employment_income_before_lsr"],
    "sstb_self_employment_income": ["sstb_self_employment_income_before_lsr"],
    "partnership_s_corp_income": ["partnership_income", "s_corp_income"],
    "total_unemployment_compensation": ["unemployment_compensation"],
    "social_security": [
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    ],
    "va_ag": ["va_ag_certified"],
    "pension_income": ["tax_exempt_pension_income", "taxable_pension_income"],
    "tax_exempt_pension_income": [
        "tax_exempt_public_pension_income",
        "tax_exempt_private_pension_income",
    ],
    "taxable_pension_income": [
        "taxable_public_pension_income",
        "taxable_private_pension_income",
    ],
    "military_retirement_income": [
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ],
    "retirement_distributions": [
        "taxable_retirement_distributions",
        "tax_exempt_retirement_distributions",
    ],
    "taxable_retirement_distributions": [
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ],
    "tax_exempt_retirement_distributions": [
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_sep_distributions",
        "tax_exempt_403b_distributions",
    ],
    "interest_income": ["tax_exempt_interest_income", "taxable_interest_income"],
    "ordinary_dividend_income": [
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ],
}
STATE_ENTRIES = ["state_code", "state_code_str", "state_name", "state_fips"]


def _entered(population, name, year, unknown):
    # A shared input array fills omitted rows with the default. Check the
    # original rows before treating the default as an entry.
    simulation = population.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get(population.entity.plural)
    if not rows:
        # Direct array inputs supply every row.
        return population.filled_array(has_input_for_period(simulation, name, year))
    if population.count % len(rows):
        return population.filled_array(unknown)
    entered = [
        isinstance(row.get(name), dict)
        and any(
            row[name].get(key) is not None
            for key in (str(year), str(year.start.year), year.start.year)
        )
        for row in rows.values()
    ]
    return np.tile(entered, population.count // len(rows))


def _outside_virginia(household, year):
    # B.8.a. Ignore the first county inferred from a state and counties
    # carried from other years. A FIPS must identify an actual county.
    county = household("county", year).decode_to_str()
    outside = (
        _entered(household, "county", year, unknown=False)
        & (county != "UNKNOWN")
        & (county != "")
        & ~np.char.endswith(county.astype(str), "_VA")
    )
    entered = _entered(household, "county_fips", year, unknown=False)
    if entered.any():
        counties = load_county_fips_dataset()
        foreign = counties.loc[counties.state != "VA", "county_fips"]
        outside |= entered & np.isin(
            household("county_fips", year).astype(str), foreign
        )
    return outside


def va_eap_lived_elsewhere_last_fall(spm_unit, period):
    """Whether an entry for last year puts the home outside Virginia (B.8.a).

    The model holds one place for a year, so last year's entry stands for
    October and November, when the state takes applications. Without an
    entry nothing is known and the result is False. A state entry goes
    before a county entry.
    """
    last_year = period.last_year
    simulation = spm_unit.simulation
    places = [*STATE_ENTRIES, "county", "county_fips"]
    if not any(has_input_for_period(simulation, x, last_year) for x in places):
        return spm_unit.filled_array(False)
    household = simulation.populations["household"]
    entered = {x: _entered(household, x, last_year, unknown=False) for x in places}
    # Another home's state_name stores California for a home that gives only
    # its state_fips, so read that home's own number.
    by_number = where(
        entered.pop("state_fips"),
        household("state_fips", last_year) != int(state_fips_by_state_code()["VA"]),
        _outside_virginia(household, last_year),
    )
    elsewhere = where(
        np.any([entered[x] for x in STATE_ENTRIES if x in entered], axis=0),
        household("state_code_str", last_year) != "VA",
        by_number,
    )
    return spm_unit.value_from_first_person(household.project(elsewhere))


def _left_out(person, source, period):
    # Income this year that reads as zero last year for want of an entry.
    last_year = period.last_year
    left_out = (
        (person(source, period) > 0)
        & (person(source, last_year) <= 0)
        & ~_entered(person, source, last_year, unknown=False)
    )
    if source not in SOURCE_PARTS or not left_out.any():
        return left_out
    # An entry for each part that is above zero this year is enough.
    parts = SOURCE_PARTS[source]
    part_left_out = [_left_out(person, part, period) for part in parts]
    has_part = [person(part, period) > 0 for part in parts]
    return left_out & (np.any(part_left_out, axis=0) | ~np.any(has_part, axis=0))


class va_eap_last_fall_known(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Last fall's SSI and income are known for Virginia EAP fuel assistance"
    documentation = (
        "Virginia counts the month before the October or November fuel application. "
        "Last fall requires stable, entered SSI from September through November "
        "consistent with income that SSI can verify. Excluded income, multiple "
        "sources or a source entered for the benefit year only can leave the prior "
        "month's total unknown. An entered state for last year must be Virginia. An "
        "out-of-state county also closes the missing-state exception (B.8.a). A state "
        "entry is needed for any member then under 19, on Medicare or certified for "
        "an auxiliary grant. If last fall is unknown, the benefit year's October SSI "
        "status, disability, annual income and housing stand in (A.9)."
    )
    reference = (
        # PDF pages 14, 32, 37-38
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
        # Fuel assistance for federal fiscal year 2026: applications from
        # October 14 to November 14, 2025.
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=4",
    )
    defined_for = StateCode.VA

    # The model has no Virginia TANF amounts for the fall of 2014. Before 2016 the
    # result is false.
    def formula_2016(spm_unit, period, parameters):
        last_year = period.last_year
        october = va_eap_october(last_year)
        last_fall = [october.offset(n) for n in (-1, 0, 1)]
        if not all(
            has_input_for_period(spm_unit.simulation, "ssi", month)
            for month in last_fall
        ):
            return spm_unit.filled_array(False)

        p = parameters(period).gov.states.va
        person = spm_unit.members
        ssi = person("ssi", october)
        receives = ssi > 0

        # Income other than SSI is entered by the year. A job that began or
        # ended during last year makes a twelfth of the year differ from the
        # month before the application.
        sources = p.dss.eap.income.sources
        other_sources = [
            source for source in (*sources.earned, *sources.unearned) if source != "ssi"
        ]

        prior_sources = {name: person(name, last_year) > 0 for name in other_sources}
        source_count = np.count_nonzero(list(prior_sources.values()), axis=0)
        had_other_income = source_count > 0
        has_other_income = np.any(
            [person(name, period) > 0 for name in other_sources], axis=0
        )
        # 20 CFR 416.1112 and 416.1124. One payment cannot distinguish
        # wages from unearned income, or reveal income excluded from SSI
        # (such as general assistance, interest or dividends).
        rules = parameters(october).gov.ssa.ssi.income
        wages = person("employment_income", last_year)
        ordinary_wages = (
            (
                wages
                > (rules.exclusions.general + rules.exclusions.earned) * MONTHS_IN_YEAR
            )
            & (wages == person("ssi_earned_income", last_year))
            & ~person(
                "is_ssi_blind_or_disabled_working_student_exclusion_eligible", last_year
            ).astype(bool)
        )
        regular = set(rules.sources.unearned) - {
            "child_support_received",
            "financial_assistance",
        }
        counted = np.any(
            [present for name, present in prior_sources.items() if name in regular],
            axis=0,
        )
        as_calculated = np.round(ssi.astype(np.float64), 2) == np.round(
            person("ssi_if_takes_up", october).astype(np.float64), 2
        )
        reduced = person("ssi_countable_income_monthly", october) > 0
        verified = reduced & (source_count == 1) & (ordinary_wages | counted)
        # SSI cannot distinguish new income from continuing income that it
        # excludes, such as the first $85 of monthly wages or general
        # assistance. An explicit zero for last year can.
        left_out = np.any(
            [_left_out(person, name, period) for name in other_sources], axis=0
        )
        income_known = where(
            receives,
            as_calculated & (verified | ~had_other_income) & ~left_out,
            ~had_other_income & ~has_other_income,
        )

        age = person("age", period)
        age_last_year = person("age", last_year)
        elderly = age >= p.dss.eap.age.elderly
        disabled = va_eap_disability_test(person, october)

        def turns(limit):
            return (age >= limit) & (age - 1 < limit)

        in_doubt = (
            ~income_known
            # SSI that started since, or an entry for last fall left out.
            | (~receives & va_eap_ssi(person, va_eap_october(period)))
            | (~receives & (person("ssi", period) > 0))
            # Last year's age or disability left out. Before 65, SSI is only
            # for blind or disabled people.
            | (np.abs(age - age_last_year) > 1)
            | (
                (receives | va_eap_disability_without_ssi(person, period))
                & ~disabled
                & ~elderly
            )
            | turns(p.dss.eap.age.elderly)
            | turns(p.dss.eap.income.child_earnings_age_limit)
        )
        for month in last_fall:
            in_doubt = (
                in_doubt
                | (receives & ~_entered(person, "ssi", month, unknown=False))
                | (np.abs(person("ssi", month) - ssi) >= 0.01)
                | (va_eap_ssi(person, month) != receives)
            )

        # TANF and Medicare premiums must be zero in both years. Last year's
        # state decides them. Without an entry it reads as another state.
        other_amounts = ["tanf", "medicare_part_a_premium", "medicare_part_b_premium"]
        no_other_amounts = (add(spm_unit, last_year, other_amounts) == 0) & (
            add(spm_unit, period, other_amounts) == 0
        )
        needs_state = (
            (age_last_year < p.dss.tanf.eligibility.age_limit.student)
            | person("va_ag_certified", october)
            | person("is_medicare_eligible", last_year)
        )
        in_virginia = spm_unit.household("state_code_str", last_year) == "VA"
        # Manual B.8.a: "Applicants must reside in the locality in which they
        # apply". Only a missing entry leaves the state open.
        household = spm_unit.simulation.populations["household"]
        state_entered = np.any(
            [
                _entered(household, name, last_year, unknown=True)
                for name in STATE_ENTRIES
            ],
            axis=0,
        )
        state_open = ~spm_unit.value_from_first_person(
            household.project(state_entered | _outside_virginia(household, last_year))
        )
        return (
            spm_unit.any(receives)
            & ~spm_unit.any(in_doubt)
            & no_other_amounts
            & (in_virginia | (state_open & ~spm_unit.any(needs_state)))
        )
