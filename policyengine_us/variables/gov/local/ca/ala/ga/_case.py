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


def case_stands(person, period):
    """One eligible adult of each case, the first of two eligible spouses."""
    eligible = person("ca_ala_general_assistance_eligible_person", period)
    spouse = spouse_in_case(person, period)
    spouse_stands = (spouse >= 0) & eligible[spouse]
    return eligible & ~(spouse_stands & (spouse < np.arange(person.count)))


def counted_cases(person, period, income):
    """One adult of each case below its maximum, or of every case if none is."""
    stands = case_stands(person, period)
    maximum = person("ca_ala_general_assistance_case_maximum", period)
    paid = stands & (income < maximum)
    return where(person.spm_unit.any(paid), paid, stands)


def case_grant(person, period, parameters):
    """Grant on each case member's row, including both spouses' income."""
    p = parameters(period).gov.local.ca.ala.general_assistance.amount
    payable = person("ca_ala_general_assistance_payable_person", period)
    count = case_total(person, period, payable)
    maximum = where(count == 2, p.married, p.single)
    income = person("ca_ala_general_assistance_case_income", period).astype(np.float64)
    return where(count > 0, max_(np.rint((maximum - income) * 100), 0) / 100, 0)
