from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_cash_this_month,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements._exempt_from_tanf_work_rule import (
    exempt_from_tanf_work_rule_by_age,
)
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.meets_snap_abawd_work_requirements import (
    calculated_abawd_work_requirements,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


def latest_answer(population, name, period, default):
    """Apply this year's starting answer and then only this row's updates."""
    simulation = population.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if not inputs:
        return np.bool_(default)
    months = period.this_year.get_subperiods(MONTH)[: period.start.month]
    supplied = [month for month in months if month in inputs]
    if not supplied:
        return np.bool_(default)

    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(population.entity.plural) or {}
    when = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def entered_periods(row):
        values = row.get(name)
        if not isinstance(values, dict):
            values = {when: values}
        return {str(key) for key, value in values.items() if value is not None}

    entries = [entered_periods(row) for row in rows.values()]
    year = str(period.this_year)
    answer = np.bool_(default)
    for month in supplied:
        stored = population(name, month)
        key = str(month)
        if not any(key in row for row in entries):
            # A later set_input supplies the entire array, including false.
            answer = stored
            continue
        # Core fills blank rows with the default. Charts repeat the original rows.
        entered = np.tile(
            [key in row or year in row for row in entries],
            population.count // len(entries),
        )
        answer = where(entered | (stored != default), stored, answer)
    return answer


def reported_aid_end(unit, period):
    """A false answer after enrollment ends coverage for this month only."""
    name = "is_tanf_enrolled"
    simulation = unit.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if period not in inputs:
        return np.bool_(False)
    earlier = period.this_year.get_subperiods(MONTH)[: period.start.month - 1]
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(unit.entity.plural)
    if not rows:
        # A direct input supplies an answer for every unit.
        enrolled = np.zeros(unit.count, dtype=bool)
        for month in earlier:
            if month in inputs:
                enrolled |= unit(name, month)
        return enrolled & ~unit(name, period)

    def ended(row):
        values = row.get(name)
        # A single unchanging answer cannot show a transition.
        if not isinstance(values, dict):
            return False
        entries = {str(k): v for k, v in values.items() if v is not None}
        annual = entries.get(str(period.this_year))
        current = entries.get(str(period), annual)
        return current is False and (
            annual is True or any(entries.get(str(month)) for month in earlier)
        )

    return np.tile([ended(row) for row in rows.values()], unit.count // len(rows))


def reported_dc_sanction(unit, period):
    """A calculated grant reduction does not establish a work sanction."""
    name = "dc_tanf_work_sanction_rate"
    simulation = unit.simulation
    if not has_input_for_period(simulation, name, period):
        return np.bool_(False)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(unit.entity.plural)
    if not rows:
        return unit(name, period) > 0
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def sanctioned(row):
        values = row.get(name)
        if not isinstance(values, dict):
            values = {default: values}
        entries = {str(k): v for k, v in values.items() if v is not None}
        return entries.get(str(period), entries.get(str(period.this_year), 0)) > 0

    return np.tile([sanctioned(row) for row in rows.values()], unit.count // len(rows))


def follows_tanf_work_rule(person, period, parameters):
    """Assume compliance for covered parents unless refusal or sanction is known.

    Under 42 USC 607(e), refusal without good cause can reduce a grant
    without ending it. Neither earnings nor the grant amount proves refusal.
    """
    year = period.this_year
    # The TANF age limits start in July 2010.
    limits = parameters(
        max(period.start, instant("2010-07-01"))
    ).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age_in_month", period)
    child = age < where(
        person("is_in_secondary_school", year), limits.student, limits.non_student
    )
    # The head and spouse of a return with a child count as the child's parents.
    claims_child = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        child & person("is_tax_unit_dependent", year)
    )
    parent = claims_child | is_parent_of_child_in_spm_unit(person, year, child)
    # 20 CAR 502-524(c) exempts a caretaker who opts out of the TEA unit.
    state = person.household("state_code_str", period)
    unit = person.spm_unit.reference_entity
    covered = tanf_cash_this_month(unit, period, parameters, for_work_rule=True)
    covered = covered & ~reported_aid_end(unit, period)
    member = unit.project(covered) & (
        (state != "AR") | person("ar_tea_unit_member", period)
    )
    if has_input_for_period(person.simulation, "tanf_person", year):
        no_share = entered_by_person(person, "tanf_person", year) & (
            person("tanf_person", year) == 0
        )
        # A withheld grant has recipient status without a paid share.
        withheld = (person.spm_unit("tanf", year) == 0) | person.spm_unit(
            "tanf_grant_withheld", period
        )
        member = member & (~no_share | withheld)

    refusal = latest_answer(
        person, "is_tanf_work_requirement_noncompliant", period, False
    )
    compliant = member & person.marital_unit.any(parent) & ~refusal
    # D.C. Code § 4-205.19f reduces the family's payment. A family rate
    # identifies a person only when exactly one member fails the work test.
    dc = state == "DC"
    if dc.any():
        failed = (
            dc
            & person("dc_tanf_is_assistance_unit_member", period)
            & ~person("dc_tanf_is_working", period)
            & ~person("dc_tanf_work_requirement_exempt", period)
        )
        identified = reported_dc_sanction(unit, period) & (unit.sum(failed) == 1)
        compliant = compliant & ~(failed & unit.project(identified))
    # Only a parent subject to the state's work rule can qualify this way.
    return compliant & ~exempt_from_tanf_work_rule_by_age(person, period, parameters)


class meets_snap_work_requirements_person(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for SNAP benefits via work requirements"
    definition_period = MONTH
    reference = (
        "https://www.fns.usda.gov/snap/work-requirements",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(iii)",
        # 20 CAR 502-524(c).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(f)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(b)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(c)(4)",
        "https://www.law.cornell.edu/uscode/text/7/2015#d_2",
        "https://www.law.cornell.edu/uscode/text/42/607#e",
    )

    def formula(person, period, parameters):
        general_work_requirements = person(
            "meets_snap_general_work_requirements", period
        )
        abawd_work_requirements = person("meets_snap_abawd_work_requirements", period)
        # The household-child ABAWD gate (7 CFR 273.24(c)(4); post-HR1
        # threshold from 7 U.S.C. 2015(o)(3)(C)) lives in
        # has_snap_abawd_household_child: a person residing with any
        # household member under the dependent-age threshold is routed
        # around the ABAWD time limit.
        has_household_child = person("has_snap_abawd_household_child", period)
        # 7 U.S.C. 2015(d)(2)(A) and (o)(3)(D): the time limit doesn't apply to
        # a person who complies with the TANF work rule. This stands here and
        # not in is_snap_abawd_exempt, because Medicaid's community engagement
        # rule passes people through whom SNAP's work rules cover. A parent who
        # complies with the TANF rule passes through too.
        follows_tanf_rule = follows_tanf_work_rule(person, period, parameters)
        # An entered result of the time limit stands for the person who has it.
        time_limit = "meets_snap_abawd_work_requirements"
        if has_input_for_period(person.simulation, time_limit, period):
            entered = entered_by_person(person, time_limit, period)
            follows_tanf_rule = follows_tanf_rule & ~entered
            # Core stores false for everybody whose answer is blank.
            if not entered.all():
                abawd_work_requirements = where(
                    entered,
                    abawd_work_requirements,
                    calculated_abawd_work_requirements(person, period, parameters),
                )
        return where(
            has_household_child,
            general_work_requirements,
            (abawd_work_requirements | follows_tanf_rule) & general_work_requirements,
        )
