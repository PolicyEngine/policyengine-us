from policyengine_us.model_api import *


def _entered_eligibility(person, period):
    simulation = person.simulation
    name = "commodity_supplemental_food_program_eligible"
    if not has_input_for_period(simulation, name, period):
        return False

    # A situation pads missing booleans with False. Keep an explicit False
    # distinct from an omitted answer, including at each point on an axis.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    entries = []
    for record in people.values():
        value = record.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        entries.append(value is not None)
    if not any(entries):
        # Direct array inputs cover the entire population.
        return True
    return np.tile(entries, person.count // len(entries))


class commodity_supplemental_food_program(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    label = "Commodity Supplemental Food Program"

    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec247-9.pdf",
        "https://squaremeals.org/Portals/8/FND%20Forms/Program%20Handbooks/CSFP_Section_3_Managing_Program_V700_260410.pdf?ver=hmAK7EiGlUy3lzXNdvcXMQ%3D%3D#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.csfp
        takes_up = person("takes_up_csfp_if_eligible", period)
        # Entered eligibility covers the whole year regardless of monthly ages.
        entered = _entered_eligibility(person, period)
        eligible = person("commodity_supplemental_food_program_eligible", period)
        if np.any(entered) and not np.all(entered):
            # In mixed batches Core supplies False for missing entries.
            # Reconstruct the annual gate for those rows from its inputs.
            state = person.household("state_code", period)
            income = person.spm_unit("csfp_countable_income", period)
            fpg = person.spm_unit("spm_unit_fpg", period)
            december = period.first_month.offset(11)
            income_ok = (
                where(
                    state == StateCode.TX,
                    person("tx_dta_csfp_income_eligible", period),
                    income / fpg <= p.fpg_limit,
                )
                | person("tx_dta_csfp_categorically_eligible", december)
                | person("ks_dcf_csfp_categorically_eligible", december)
            )
            county_ok = select(
                [state == StateCode.KS, state == StateCode.MA, state == StateCode.IL],
                [
                    person.household("ks_dcf_csfp_county_eligible", period),
                    person.household("ma_dese_csfp_county_eligible", period),
                    person.household("il_dhs_csfp_county_eligible", period),
                ],
                default=True,
            )
            calculated = (person("age", period) >= p.min_age) & income_ok & county_ok
            eligible = where(entered, eligible, calculated)
        # The annual eligibility gate still checks December participation.
        # Only Texans above the direct income limit need certification
        # through SNAP, SSI or Extra Help (Texas Handbook, Section 3).
        months = period.get_subperiods(MONTH)
        helped = [
            person("tx_dta_csfp_categorically_eligible", month) for month in months
        ]
        needs_help = np.any(helped, axis=0) & ~person(
            "tx_dta_csfp_income_eligible", period
        )
        certified = ~needs_help
        packages = 0
        ages = [person("age_in_month", month) for month in months]
        # Core divides an annual monthly_age across all twelve months.
        # Recover the yearly age only when every share matches that entry.
        age = person("age", period)
        divided = np.all(np.isclose(ages, age / MONTHS_IN_YEAR), axis=0)
        for monthly_age, participating in zip(ages, helped):
            # 7 CFR 247.9(a) applies to every package. Certification starts
            # when both age and participation qualify, including a birthday
            # month, and lasts through December.
            old_enough = entered | (where(divided, age, monthly_age) >= p.min_age)
            certified = certified | (old_enough & participating)
            packages = packages + (old_enough & certified)
        return p.amount * eligible * takes_up * (packages / MONTHS_IN_YEAR)
