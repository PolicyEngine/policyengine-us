from policyengine_us.model_api import *


def spouse_in_case(person, period):
    """Row of the spouse or registered partner in the person's case, or -1.

    GA Regulations 9-5-0.111: "Married couples or legal domestic partners
    living together shall be considered one GA household." Every other adult is
    a case of their own (9-1-1.23), because parents and grown children owe each
    other no support (9-4-3.1). A shared marital unit shows the couple, also if
    the two file separate returns, as registered partners do.
    """
    spouse = person("ssi_co_resident_spouse_index", period.this_year)
    spm_unit_id = person.spm_unit.reference_entity.members_entity_id
    return where((spouse >= 0) & (spm_unit_id[spouse] == spm_unit_id), spouse, -1)


def case_total(person, period, values):
    """Each person's value plus that of the spouse in the same case."""
    spouse = spouse_in_case(person, period)
    return values + where(spouse >= 0, values[spouse], 0)
