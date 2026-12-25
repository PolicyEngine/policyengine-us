from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


def _ward_siblings(person, period, ward):
    """Identify siblings and half-siblings with a shared reported parent."""
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    sibling = np.zeros(person.count, dtype=bool)
    if np.any(ward & ((first != 0) | (second != 0))):
        for row in group_member_indices(person.spm_unit):
            for parent in (first, second):
                sibling |= (
                    (row >= 0)
                    & ward[row]
                    & (parent[row] != 0)
                    & ((first == parent[row]) | (second == parent[row]))
                )
    return sibling


class ma_eaedc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts EAEDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "Reported membership overrides inference. Use a stable person ID "
        "to break ties for a single applicant or caregiver. Treat two "
        "qualifying spouses as one unit. Include one caretaker, "
        "unrelated dependent children and siblings identified by parent IDs. "
        "When a child qualifies for TAFDC, the model pays one program for "
        "the household and omits a possible separate EAEDC grant for wards. "
        "Without an identifiable category, keep the SPM unit for the income test."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-700",
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        candidate = report != report.possible_values.EXCLUDED
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        age = person("age_in_month", period)
        head = person("is_tax_unit_head_or_spouse", period.this_year)
        disabled = person("is_disabled", period.this_year)
        ssi = person("is_ssi_eligible", period)
        individual = candidate & head & ~ssi & ((age >= p.elderly) | disabled)
        # Use entity IDs so reordering the people does not select another adult.
        order = np.asarray(person.ids)
        applicant = person.get_rank(unit, order, individual) == 0
        # Pending clarification of 704.310(A), keep jointly qualifying
        # spouses in one unit. The income formula counts each member once.
        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_row = max_(spouse, 0)
        unit_id = unit.reference_entity.members_entity_id
        applicant = applicant | (
            individual
            & (spouse >= 0)
            & (unit_id == unit_id[spouse_row])
            & applicant[spouse_row]
        )
        caretaker = candidate & head & (age >= p.caretaker) & ~ssi
        caregiver = person.get_rank(unit, order, caretaker) == 0

        ward = person("ma_eaedc_eligible_dependent", period)
        custody = person("ma_eaedc_caretaker_custody_eligible", period)
        # Verification applies to every ward, including those who opt out.
        verified = unit.any(ward) & ~unit.any(ward & ~custody)
        # An explicit EAEDC dependent input identifies an unrelated child
        # even when the relationship input is left at its default.
        tafdc_child = ~ward & person("ma_tafdc_eligible_dependent", period.this_year)
        children = ward | _ward_siblings(person, period, ward)
        caretaker_applies = caregiver & ~unit.any(tafdc_child)
        family = (children | caretaker_applies) & ~ssi & ~tafdc_child
        # Determine the category before applying individual membership reports.
        inferred = np.select(
            [
                verified & unit.any(head & (age >= p.caretaker)),
                unit.any(individual),
                unit("ma_eaedc_eligible_disabled_dependent_present", period),
            ],
            [family, applicant, caregiver],
            default=True,
        )
        return where(
            report == report.possible_values.UNSPECIFIED,
            inferred,
            report == report.possible_values.INCLUDED,
        )
