from policyengine_us.model_api import *


def reports_safety_net_assistance(person, year):
    sources = person("census_group_income_sources_received", year)
    names = np.char.replace(sources.astype(str), " ", "")
    names = np.char.add(np.char.add(",", names), ",")
    return (np.char.find(names, ",ny_safety_net_assistance,") >= 0) | (
        np.char.find(names, ",ny_safety_net_assistance_for_benefits,") >= 0
    )


class ny_safety_net_assistance_replaces_family_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New York Safety Net Assistance replaces Family Assistance"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/SOS/158"

    def formula(spm_unit, period, parameters):
        paid = spm_unit("ny_safety_net_assistance", period) > 0
        if not np.any(paid):
            return paid
        person = spm_unit.members
        year = period.this_year
        caretaker = person("ny_safety_net_assistance_parent_or_caretaker", year)
        adult = person("age", year) >= 18
        return paid & (
            spm_unit("ny_safety_net_assistance_received", period)
            | (spm_unit.nb_persons() == 1)
            | ~spm_unit.any(adult & ~caretaker)
            | spm_unit.any(caretaker & reports_safety_net_assistance(person, year))
        )
