from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.mt.dphhs.liheap.eligibility._application import (
    application_months,
    heating_season,
    prior_reference_periods,
    receives_tanf,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def _parents(person, year, children):
    # Only use tax roles for children without parent links.
    unlinked = children & ~has_parent_ids(person, year)
    return (linked_child_count(person, year, children) > 0) | (
        person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(unlinked)
    )


def _siblings(person, unit_month, unit_year, parent_or_spouse):
    # TANF 201-1 includes minor siblings and stepsiblings even when they
    # fail the payment screen. Use tax roles only when parent IDs are absent.
    sibling = (
        ~has_parent_ids(person, unit_year)
        & person("is_related_to_head_or_spouse", unit_year)
        & person.tax_unit.any(parent_or_spouse)
    )
    for parent in co_resident_parent_indices(person, unit_year):
        sibling |= (parent >= 0) & parent_or_spouse[np.maximum(parent, 0)]
    return sibling & person("mt_tanf_eligible_child", unit_month)


class MTLIHEAPCategoricalEligibility(Enum):
    SNAP = "SNAP"
    SSI_TANF = "SSI or TANF"
    NONE = "None"


class mt_liheap_categorical_eligibility(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = MTLIHEAPCategoricalEligibility
    default_value = MTLIHEAPCategoricalEligibility.NONE
    definition_period = YEAR
    label = "Montana LIHEAP categorical eligibility"
    defined_for = StateCode.MT
    reference = (
        "https://rules.mt.gov/policy-library-documents/application/pdf/5475239b875d29ebe7cf1f12b38458830f87a4a18c8dd600b7548603204fccd9#page=1",
        "https://rules.mt.gov/policy-library-documents/application/pdf/325b36e5abb6a3bfa036c3802fc997ed50711b5407868ec8f4b61eabc538e3ed#page=3",
        "https://rules.mt.gov/policy-library-documents/application/pdf/fa158b2cdbf766e585e1fbf5811523e0dff4e760111590ae75d0456ee81551ad#page=3",
        # PDF pages 31-33
        "https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=31",
        # PDF pages 1-2
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
        "https://liheapch.acf.gov/docs/2026/state-plans/MT_Plan_2026.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        receives_ssi = person("mt_liheap_receives_ssi", period)
        snap_categorical = spm_unit.filled_array(False)
        ssi_tanf_categorical = spm_unit.filled_array(False)
        for applies, application in application_months(spm_unit, period):
            p = parameters(
                heating_season(application)
            ).gov.states.mt.dphhs.liheap.categorical
            # Section 3.11 checks SNAP in the application month.
            snap_categorical |= (
                applies
                & (
                    (spm_unit("snap", application) > 0)
                    | spm_unit("receives_snap", application)
                )
                & spm_unit.all(
                    ~person("is_snap_excluded_member", application)
                    | person("is_snap_institution_resident", application)
                )
            )

            # Use the preceding month's grant and filing unit together.
            _, unit_month, unit_year = prior_reference_periods(
                spm_unit.simulation, application
            )
            tanf = receives_tanf(spm_unit, application, parameters)
            child = person("mt_tanf_payment_eligible_child", unit_month)
            # An SSI child can qualify their parent for TANF while being
            # excluded from TANF payment itself.
            qualifying_child = child | (
                person("mt_tanf_eligible_child", unit_month) & receives_ssi
            )
            # TANF 201-1 includes parents and their spouses even if immigration
            # status excludes them from payment. A separate tax head need
            # not be a parent of any child receiving the grant.
            filing_parent = _parents(person, unit_year, qualifying_child)
            parent_or_spouse = _ssi_couple_total(person, unit_year, filing_parent) > 0
            sibling = _siblings(person, unit_month, unit_year, parent_or_spouse)
            # Without a qualifying child, a pregnant TANF recipient and her
            # co-resident spouse form the filing unit under TANF 201-1.
            pregnant_adult = (
                ~person.spm_unit.any(qualifying_child)
                & person("is_pregnant", unit_year)
                & person("mt_tanf_payment_eligible_parent", unit_month)
            )
            adult_only = _ssi_couple_total(person, unit_year, pregnant_adult) > 0
            tanf_covered = spm_unit.project(tanf) & (
                child | sibling | parent_or_spouse | adult_only
            )

            # SSA considers spouses of both recipients and resident parents
            # of minors (20 CFR 416.1160(d) and 416.1202(b)).
            ssi_child = receives_ssi & (
                person("age_in_month", unit_month) < p.minor_child_age
            )
            ssi_parent = _parents(person, unit_year, ssi_child)
            ssi_covered = (
                _ssi_couple_total(person, unit_year, receives_ssi | ssi_parent) > 0
            )
            ssi_tanf_categorical |= (
                applies
                & (spm_unit.any(receives_ssi) | tanf)
                & spm_unit.all(tanf_covered | ssi_covered)
            )
        # Manual section 3.10 checks SNAP first, then SSI and TANF.
        return select(
            [snap_categorical, ssi_tanf_categorical],
            [
                MTLIHEAPCategoricalEligibility.SNAP,
                MTLIHEAPCategoricalEligibility.SSI_TANF,
            ],
            default=MTLIHEAPCategoricalEligibility.NONE,
        )
