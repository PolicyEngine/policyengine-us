from policyengine_us.model_api import *


def family_unsettled_support(tax, period):
    person = tax.members
    ssi = person("nd_tanf_receives_ssi", period)
    caretaker = person("nd_tanf_is_caretaker", period)
    counts = caretaker & ssi if support_counts(period) else caretaker | ~ssi
    return _support_left(tax, period, counts)


def support_counts(period):
    return period.start >= to_period("2026-04").start


def _support_left(spm_unit, period, counts):
    person = spm_unit.members
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    return spm_unit.sum(where(counts, max_(support - excluded, 0), 0))


class nd_tanf_unsettled_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support that may or may not count for North Dakota TANF"
    documentation = (
        "Support received that the entries don't settle. The model leaves it out "
        "of income, and then it doesn't deduct the support that the family pays "
        "either. An amount entered for a caretaker on SSI can be for a child at "
        "home, for a child elsewhere or for the caretaker. Enter it for the child "
        "it is for, or in nd_tanf_excluded_child_support. Before April 2026 the "
        "state counted what the other parent paid directly to the family, but not "
        "what an agency collected. Enter the first as financial_assistance instead "
        "of child support, and the second in nd_tanf_excluded_child_support."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_20_15_02.htm",
        # Edition of October 2023, in force until March 2026
        "https://www.nd.gov/dhs/policymanuals/40019/Archive%20Documents/2026/26.1/400_19_55_20_15_02.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        ssi = person("nd_tanf_receives_ssi", period)
        is_caretaker = person("nd_tanf_is_caretaker", period)
        return _support_left(spm_unit, period, is_caretaker | ~ssi)

    def formula_2026_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        ssi = person("nd_tanf_receives_ssi", period)
        is_caretaker = person("nd_tanf_is_caretaker", period)
        return _support_left(spm_unit, period, is_caretaker & ssi)
