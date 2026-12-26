from policyengine_us.model_api import *


class nd_ccap_child_in_payable_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "North Dakota CCAP child attends care that can be paid"
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_45_05.htm"

    def formula(person, period, parameters):
        return care_outside_kinship(person, period)

    def formula_2026_10_01(person, period, parameters):
        waived_care_only = person.spm_unit("nd_ccap_diversion_waived_care_only", period)
        return where(
            waived_care_only,
            eligible_non_ssi_child_in_care(person, period),
            care_outside_kinship(person, period),
        )


def eligible_non_ssi_child_in_care(person, period):
    return (
        person("nd_ccap_eligible_child", period)
        & care_outside_kinship(person, period)
        & (person("ssi", period) <= 0)
    )


def care_outside_kinship(person, period):
    return person("nd_ccap_child_in_care", period) & ~person(
        "nd_ccap_kinship_care_covered", period
    )
