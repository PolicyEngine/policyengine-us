from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.otda.safety_net_assistance.ny_safety_net_assistance_replaces_family_assistance import (
    reports_safety_net_assistance,
)


class ny_safety_net_assistance_for_benefits(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York Safety Net Assistance included in benefits"
    definition_period = YEAR
    unit = USD
    # Direct inputs bypass defined_for, so apply the state gate to the total.
    defined_for = StateCode.NY
    documentation = (
        "Count a replacement payment once, even with directly entered SSI. "
        "Otherwise exclude months when everyone receives SSI or a supplement. "
        "When Family Assistance continues and the payment cannot be assigned "
        "to a caretaker, count it only if another adult reports it."
    )
    reference = "https://www.nysenate.gov/legislation/laws/SOS/159"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        other_recipient = spm_unit.any(
            (person("age", period) >= 18)
            & ~person("ny_safety_net_assistance_parent_or_caretaker", period)
            & reports_safety_net_assistance(person, period)
        )
        total = 0
        for month in period.get_subperiods(MONTH):
            payment = spm_unit("ny_safety_net_assistance", month)
            if not np.any(payment):
                continue
            ambiguous = (
                (spm_unit("ny_ccap_family_assistance", month) > 0)
                & ~spm_unit(
                    "ny_safety_net_assistance_replaces_family_assistance", month
                )
                & ~other_recipient
            )
            receives_ssi = (person("ssi", month) > 0) | (person("ny_ssp", month) > 0)
            replaced = person("ny_safety_net_assistance_replaces_ssi", month)
            include = ~ambiguous & spm_unit.any(replaced | ~receives_ssi)
            total = total + where(include, payment, 0)
        return total
