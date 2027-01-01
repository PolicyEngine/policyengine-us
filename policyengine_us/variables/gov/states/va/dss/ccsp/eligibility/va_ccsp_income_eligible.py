from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.income.va_ccsp_countable_income import (
    annual_caretaker_income,
    annual_income_cents,
    monthly_income,
    stored_cents,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    named_parents,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.income.va_ccsp_smi import (
    annual_smi_for_month,
)


def _entered(spm_unit, name, period):
    """Core fills omitted rows with zero when another unit supplies an input."""
    simulation = spm_unit.simulation
    if not has_input_for_period(simulation, name, period):
        return np.zeros(spm_unit.count, dtype=bool)
    if period.start < (2023, 8, 1):
        return np.ones(spm_unit.count, dtype=bool)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("spm_units", {})
    holder = simulation.get_holder(name)
    if not rows or any(
        month == period for _, month in getattr(holder, "_ltss_set_inputs", ())
    ):
        return np.ones(spm_unit.count, dtype=bool)

    def supplied(entry):
        if not isinstance(entry, dict):
            return entry is not None
        return any(
            value is not None and to_period(key).contains(period)
            for key, value in entry.items()
        )

    entries = [supplied(row.get(name)) for row in rows.values()]
    for group in situation.get("axes") or ():
        for axis in group:
            covered = to_period(axis.get("period") or period).contains(period)
            if axis["name"] == name and covered:
                entries[axis.get("index") or 0] = True
    if not any(entries):
        # A direct input array covers every unit.
        return np.ones(spm_unit.count, dtype=bool)
    return np.resize(entries, spm_unit.count)


def income_by_unit(spm_unit, period, parameters):
    """Return each unit's monthly income and whether the unit entered it.

    A unit without an entry keeps its calculated income beside one that enters it.
    """
    income = spm_unit("va_ccsp_countable_income", period)
    entered = _entered(spm_unit, "va_ccsp_countable_income", period)
    if entered.any() and not entered.all():
        computed = monthly_income(spm_unit, period, parameters)
        income = where(entered, income, computed.astype(np.float32))
    return income, entered


class va_ccsp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income-eligible for Virginia Child Care Subsidy Program"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://law.lis.virginia.gov/vacode/title22.1/chapter14.1/section22.1-289.03/",
        "https://law.lis.virginia.gov/vacode/title22.1/chapter14.1/section22.1-289.08:2/",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(2)(i)",
    )

    def formula(spm_unit, period, parameters):
        gov = parameters(period).gov
        p = gov.states.va.dss.ccsp.income
        p_loc = gov.states.va.dss.ccsp.localities
        countable_income, income_entered = income_by_unit(spm_unit, period, parameters)
        fpg = spm_unit("va_ccsp_fpg", period)
        smi_entered = _entered(spm_unit, "va_ccsp_smi", period)
        annual_smi = annual_smi_for_month(spm_unit, period, parameters)
        if smi_entered.any():
            monthly_smi = spm_unit("va_ccsp_smi", period)
            annual_smi = where(
                smi_entered, monthly_smi.astype(np.float64) * MONTHS_IN_YEAR, annual_smi
            )

        def monthly_smi_limit(rate):
            # Apply the rate before rounding SMI to a monthly float32. Match
            # annual earnings, which Core stores as float32 before dividing.
            return (annual_smi * rate).astype(np.float32) / MONTHS_IN_YEAR

        # New applicants: FPG-based limit by locality group
        locality_group = spm_unit("va_ccsp_locality_group", period.this_year)
        fpg_rate = p.initial_eligibility_fpg_rate[locality_group]
        initial_limit = fpg * fpg_rate

        # Redetermination and the Fairfax/Alexandria cap use 85% SMI.
        exit_limit = monthly_smi_limit(p.exit_smi_rate)
        county = spm_unit.household("county_str", period)
        is_fairfax_alexandria = np.isin(county, p_loc.fairfax_alexandria)
        fa_limit = min_(fpg * p.fairfax_alexandria_fpg_rate, exit_limit)
        initial_limit = where(is_fairfax_alexandria, fa_limit, initial_limit)

        person = spm_unit.members
        age = person("age", period.this_year)
        adult = age >= 18
        role = person("va_ccsp_family_role", period.this_year)
        roles = role.possible_values
        grandparent = person("is_grandparent_raising_grandchild", period.this_year)
        caretaker = (role == roles.OTHER_CARETAKER) | (
            (role == roles.NOT_STATED) & grandparent
        )
        _, all_in_care_have_parent = named_parents(spm_unit, period, adult, role)
        has_parent = (
            spm_unit.any(adult & (role == roles.PARENT)) | all_in_care_have_parent
        )
        caretaker_family = spm_unit.any(adult & caretaker) & ~has_parent
        caretaker_limit = min_(fpg * p.other_caretaker_fpg_rate, exit_limit)
        initial_limit = where(caretaker_family, caretaker_limit, initial_limit)

        enrolled = spm_unit("va_ccsp_enrolled", period)
        income_limit = where(enrolled, exit_limit, initial_limit)

        # The young-child route applies before kindergarten.
        start = person("va_ccsp_kindergarten_start_month", period.this_year)
        current_month = period.start.year * 100 + period.start.month
        started_school = p.young_child_excludes_kindergarten & where(
            start != 0,
            start <= current_month,
            person("is_in_k12_school", period.this_year),
        )
        has_young_child = spm_unit.any(
            (age < p.young_child_age_threshold) & ~started_school
        )
        young_child_limit = monthly_smi_limit(p.young_child_smi_rate)
        income_limit = where(
            has_young_child & ~enrolled,
            max_(initial_limit, young_child_limit),
            income_limit,
        )

        income_test_passed = countable_income <= income_limit
        # 8VAC20-790-40(C)(1) includes equality. Only replace the ordinary
        # locality comparison when that limit governs the application.
        if period.start.year >= 2023:
            local = (
                ~enrolled
                & ~is_fairfax_alexandria
                & ~caretaker_family
                & ~(has_young_child & (young_child_limit > initial_limit))
            )
            if np.any(local):
                annual_fpg = spm_unit("va_ccsp_fpg", period.this_year)
                limit_cents = np.rint(annual_fpg.astype(np.float64) * fpg_rate * 100)
                # Pass the stored amount, where a unit without an entry has
                # zero. A calculated month would count as an entry there.
                income_cents = annual_income_cents(
                    spm_unit,
                    period,
                    parameters,
                    spm_unit("va_ccsp_countable_income", period),
                )
                income_test_passed = where(
                    local, income_cents <= limit_cents, income_test_passed
                )

        # Guidance Manual pp. 56–57 and 8VAC20-790-40(F)(3).
        initial_caretaker = caretaker_family & ~enrolled & ~has_young_child
        if period.start >= (2023, 8, 1) and initial_caretaker.any():
            annual_income, ambiguous = annual_caretaker_income(
                spm_unit, period, parameters
            )
            if income_entered.any():
                cents, uncertain = stored_cents(countable_income)
                annual_income = where(
                    income_entered, cents * MONTHS_IN_YEAR / 100, annual_income
                )
                ambiguous = where(income_entered, uncertain, ambiguous)
            caretaker_smi = annual_smi
            if smi_entered.any():
                cents, uncertain = stored_cents(monthly_smi)
                caretaker_smi = where(
                    smi_entered, cents * MONTHS_IN_YEAR / 100, annual_smi
                )
                ambiguous |= smi_entered & uncertain
            annual_fpg = spm_unit("va_ccsp_fpg", period.this_year).astype(np.float64)
            limit = min_(
                annual_fpg * p.other_caretaker_fpg_rate, caretaker_smi * p.exit_smi_rate
            )
            # A whole-dollar median times the size factor and 85% has at
            # most four decimal places. Preserve fractional cents at equality.
            limit = np.round(limit, 4)
            income_test_passed = where(
                initial_caretaker & ~ambiguous,
                annual_income <= limit,
                income_test_passed,
            )

        # Categorical eligibility waives the locality limit.
        income_waived = spm_unit("va_ccsp_income_test_waived", period)
        categorical_limit = monthly_smi_limit(gov.hhs.ccdf.income_limit_smi)
        return income_test_passed | (
            income_waived & (countable_income <= categorical_limit)
        )
