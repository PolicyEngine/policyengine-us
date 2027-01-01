from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def receives_by_may(spm_unit, period):
    """Whether receipt in the season puts the unit under 42 U.S.C. 8624(b)(2)(A).

    The 2022-2023 Guidelines (E-1, page 5) run the program to May 31, so SNAP and
    SSI count from January to May. TANF and the pension are yearly entries.
    8624(i) leaves out SSI that is reduced in a medical facility or by one third
    in another person's household, and a child's SSI beside a parent. A child
    with both parent IDs blank is assumed to live with a parent. With one ID
    blank, the same assumption applies if someone at home reports more children
    than the parent IDs identify.
    """
    person = spm_unit.members
    first, second = co_resident_parent_indices(person, period)
    one_blank = (person("parent_1_id", period) == 0) | (
        person("parent_2_id", period) == 0
    )
    more_children = person("own_children_in_household", period) > linked_child_count(
        person, period
    )
    # Another household's is_child input can mask the age test for this child.
    with_parent = (person("age", period) < 18) & (
        ~has_parent_ids(person, period)
        | (first >= 0)
        | (second >= 0)
        | (one_blank & person.household.any(more_children))
    )
    receives = (spm_unit("tanf", period) > 0) | spm_unit.any(
        person("receives_veterans_pension", period)
    )
    for number in range(5):
        month = period.first_month.offset(number, "month")
        living = person("ssi_federal_living_arrangement", month)
        # An explicit arrangement elsewhere can leave this person with the
        # default OWN_HOUSEHOLD despite evidence of a reduced rate.
        reduced = person("ssi_medical_facility_rate_applies", month) | (
            person("ssi_lives_in_another_persons_household", month)
            & person("ssi_receives_shelter_from_others_in_household", month)
            & person("ssi_others_pay_all_meals", month)
        )
        own_household = (living == living.possible_values.OWN_HOUSEHOLD) & ~reduced
        ssi = (person("ssi", month) > 0) & own_household & ~with_parent
        receives = receives | spm_unit.any(ssi) | (spm_unit("snap", month) > 0)
    return receives


class oh_liheap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Ohio HEAP annual income limit"
    defined_for = StateCode.OH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/8624#b_2",
        "https://uscode.house.gov/us/usc/t42/s8624/#b-2-B",
        "https://www.law.cornell.edu/uscode/text/42/8624#i",
        "https://irp.cdn-website.com/aa88b0b1/files/uploaded/2022-24%20ATTACHMENT%202022-2023%20EAP%20Guidelines%20%281%29.pdf#page=7",
        "https://clevelandohio.gov/sites/clevelandohio/files/aging/2024-2025_HEAP_application_B_W_1.pdf#page=1",
        "https://www.clevelandohio.gov/sites/clevelandohio/files/aging/Home%20repair%20Applications/2025-2026_HEAP_application_B_W.pdf#page=1",
        "https://www.lccaa.net/wp-content/uploads/2026/07/2026-2027-EAP-Application-7-2026.pdf#page=1",
        # 2026-2027 Guidelines, section E-2.2.
        # PDF pages 7-8
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=7",
        "https://occ.ohio.gov/sites/default/files/2026-08/OCC-Home-Energy-Assistance-Program-HEAP_0.pdf#page=1",
        # HHS 60% SMI tables, Ohio row for sizes 7-12 and footnotes.
        # PDF pages 5-6
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM%202024-02_Att4SMITable.pdf#page=5",
        # PDF pages 5-6
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM2025-02_SMIStateTable_Att4.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.liheap.eligibility
        size = spm_unit("oh_liheap_household_size", period)
        state_group = spm_unit.household("state_group_str", period)
        state = spm_unit.household("state_code_str", period)
        guideline = fpg(
            max_(size, 1),
            state_group,
            period,
            parameters,
            year_lag=p.fpg_year_lag,
        )
        # Ohio prints 175% FPG for every size in 2022-23 and 2023-24.
        fpg_limit = np.floor(guideline * p.fpg_rate)
        if period.start.year in (2023, 2024):
            # 42 U.S.C. 8624(b)(2)(B) caps the printed limits at the
            # greater of 150% FPG and 60% of the same fiscal year's SMI.
            federal = parameters(period).gov.hhs.liheap
            smi_limit = liheap_smi_limit(
                size, state, federal.smi_limit, period, parameters
            )
            ceiling = max_(guideline * federal.fpg_limit, smi_limit)
            # 42 U.S.C. 8624(b)(2)(A): the ceiling of (B) doesn't bind a
            # household in which somebody receives SSI, TANF, SNAP or a
            # needs-based veterans' pension.
            receives = receives_by_may(spm_unit, period)
            limit = where(receives, fpg_limit, min_(fpg_limit, ceiling))
            return where(size > 0, limit, 0)
        # Larger units use 60% of SMI for the federal fiscal year that starts in
        # the program season (smi_year_lag of zero): printed in the 2026-27
        # Guidelines and inferred from the federal cap for 2024-25 and 2025-26.
        smi_date = period.start.offset(-int(p.smi_year_lag), "year")
        # The HHS floor order reproduces every HHS FFY2025 and FFY2026 amount
        # and the five 2026-27 Guidelines limits for sizes 8 to 12.
        smi_limit = liheap_smi_limit(size, state, p.smi_rate, smi_date, parameters)
        limit = where(size <= p.maximum_fpg_household_size, fpg_limit, smi_limit)
        return where(size > 0, limit, 0)
