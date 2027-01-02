from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def pregnancy_window(person, period):
    """Return whether the pregnancy is dated and within four months of delivery."""
    name = "current_pregnancy_month"
    sim = person.simulation
    inputs = sim.get_holder(name).get_input_periods(sim.branch_name)
    last = np.full(person.count, -1)
    month = last.copy()
    # Like WIC, advance a repeated entry from its first month. A zero
    # ends the pregnancy, but a blank in another person's row does not.
    for when in sorted(inputs, key=lambda p: p.start):
        if when.start > period.start:
            break
        entry = person(name, when)
        changed = reported(person, name, when) & (entry != last)
        elapsed = (period.start.year - when.start.year) * MONTHS_IN_YEAR
        elapsed += period.start.month - when.start.month
        month = where(changed, entry + elapsed, month)
        last = where(changed, entry, last)
    # ESA Policy Manual IV.6.3. The final four months are six through nine.
    return last >= 0, (last > 0) & (month >= 6) & (month <= 9)


class dc_tanf_demographic_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for DC Temporary Assistance for Needy Families (TANF) based on demographics"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.63",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(d)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA-Policy-Manual-Combined-Revised-2.pdf#page=129",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        pap_eligible_child = person("dc_pap_eligible_child", period)
        related_to_head_or_spouse = person("is_related_to_head_or_spouse", period)
        pregnant = person("is_pregnant", period)
        dated, due = pregnancy_window(person, period)
        related_child = pap_eligible_child & related_to_head_or_spouse
        pregnant = pregnant & (~dated | due | person.spm_unit.any(related_child))
        immigration_status_eligible = person(
            "dc_tanf_immigration_status_eligible_person", period
        )

        # A pregnancy qualifies the family only if the pregnant person is in the
        # TANF unit. A related child who gets SSI isn't, but still qualifies the
        # caretaker (ESA Policy Manual, PDF page 101).
        member = person("dc_tanf_is_assistance_unit_member", period)

        return related_child | (pregnant & immigration_status_eligible & member)
