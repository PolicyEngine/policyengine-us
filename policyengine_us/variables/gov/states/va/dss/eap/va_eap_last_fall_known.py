from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_disabled import (
    va_eap_disability_test,
    va_eap_disability_without_ssi,
    va_eap_october,
    va_eap_ssi,
)


def _wages_entered(person, year):
    # A shared input array fills omitted people with zero. Check the original
    # rows before treating a zero as an explicit report of no wages.
    simulation = person.simulation
    names = ("employment_income", "employment_income_before_lsr")
    if not any(has_input_for_period(simulation, name, year) for name in names):
        return person.filled_array(False)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows:
        # Direct array inputs supply every person.
        return person.filled_array(True)
    if person.count % len(rows):
        return person.filled_array(False)
    entered = [
        any(
            isinstance(row.get(name), dict)
            and any(
                row[name].get(key) is not None for key in (str(year), year.start.year)
            )
            for name in names
        )
        for row in rows.values()
    ]
    return np.tile(entered, person.count // len(rows))


class va_eap_last_fall_known(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Last fall's SSI and income are known for Virginia EAP fuel assistance"
    documentation = (
        "Virginia counts the month before the October or November fuel application. "
        "Last fall requires stable, entered SSI from September through November "
        "consistent with income that SSI can verify. Excluded income or multiple "
        "sources can leave the prior month's total unknown. Last year's state is "
        "needed for any member then under 19, on Medicare or certified for an "
        "auxiliary grant. If last fall is unknown, the benefit year's October SSI "
        "status and annual income stand in."
    )
    reference = (
        # PDF pages 14, 37-38
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
        # Fuel assistance for federal fiscal year 2026: applications from
        # October 14 to November 14, 2025.
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=4",
    )
    defined_for = StateCode.VA

    def formula(spm_unit, period, parameters):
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
        # Full SSI cannot distinguish a new job from continuing wages
        # within the general and earned exclusions. An explicit zero can.
        no_income = ~had_other_income & (
            (person("employment_income", period) <= 0)
            | _wages_entered(person, last_year)
        )
        income_known = where(
            receives,
            as_calculated & (verified | no_income),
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
        return (
            spm_unit.any(receives)
            & ~spm_unit.any(in_doubt)
            & no_other_amounts
            & (in_virginia | ~spm_unit.any(needs_state))
        )
