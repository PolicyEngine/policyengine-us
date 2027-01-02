from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def _early_members(person, period):
    """Use the reported application, retaining the foster screen for blanks."""
    simulation = person.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )
    people = situation.get("people", {})

    def reported(name):
        # Core fills unreported calculated fields with zero. Check the
        # original row, including the sign before dividing annual -1 inputs.
        if not people or not any(name in row for row in people.values()):
            return person.filled_array(True)
        mask = []
        for row in people.values():
            entry = row.get(name)
            if not isinstance(entry, dict):
                entry = {default: entry}
            answers = [
                (to_period(key).size_in_months, value)
                for key, value in entry.items()
                if key is not None
                and value is not None
                and to_period(key).contains(period)
            ]
            mask.append(
                bool(answers)
                and (
                    name != "or_erdc_filing_group_override"
                    or float(min(answers)[1]) >= 0
                )
            )
        return np.resize(mask, person.count)

    included = person.filled_array(True)
    for name in ("or_erdc_filing_group_override", "or_erdc_filing_group_id"):
        if not has_input_for_period(simulation, name, period):
            continue
        group = person(name, period)
        known = reported(name) & (group >= 0)
        first = person.spm_unit.min(where(known & (group > 0), group, np.inf))
        if name == "or_erdc_filing_group_override":
            known = ~person.spm_unit.any(~known)
        included = where(known & np.isfinite(first), group == first, included)

    name = "or_erdc_filing_group_member"
    if has_input_for_period(simulation, name, period):
        included = where(reported(name), person(name, period), included)
    return included


class or_erdc_expanded_child_welfare_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for Oregon ERDC through Expanded Child Welfare"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0025"
    )

    def formula(spm_unit, period, parameters):
        # OAR 414-175-0025(1)(b)(B) grants Expanded Child Welfare eligibility
        # for use of Child Welfare protective services; we track foster care
        # receipt but not Child Abuse Prevention or Family Reunification
        # services, so those pathways are omitted.
        if period.start.year < FIRST_MODELED_YEAR:
            person = spm_unit.members
            return spm_unit.any(
                person("is_in_foster_care", period) & _early_members(person, period)
            )
        person = spm_unit.members
        return spm_unit.any(
            person("is_in_foster_care", period)
            & person("or_erdc_filing_group_member", period)
        )
