from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    children_in_home,
    meets_custody_rule,
)


class ma_eaedc_eligible_caretaker_family(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible caretaker family for the Massachusetts EAEDC"
    definition_period = MONTH
    # PDF pages 114–115
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        ward, children, tafdc_child = children_in_home(person, period)
        custody = meets_custody_rule(person, period)
        caretaker = adults_who_care_for(person, period, parameters, ward)
        # 703.700(C) needs a dependent child in the unit "unless all the
        # dependent children and siblings or half-siblings living in the same
        # home are eligible for and/or receiving SSI."
        all_on_ssi = ~spm_unit.any(children & ~person("is_ssi_eligible", period))
        child_test = spm_unit.any(member & ward) | (
            all_on_ssi & spm_unit.any(member & caretaker)
        )
        # A failed custody test closes the case even when that ward gets SSI
        # or lacks an eligible status and so stays out of the unit.
        return (
            child_test
            & ~spm_unit.any(ward & ~custody)
            & spm_unit.any(caretaker)
            & ~spm_unit.any(tafdc_child)
        )
