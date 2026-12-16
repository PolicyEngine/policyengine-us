from policyengine_us.model_api import *
from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_established_spouse_indices,
    _ssi_is_married,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    household_has_parent_ids,
    unlinked_parent,
)


class wa_msp_family_size(Variable):
    value_type = int
    entity = Person
    label = "Washington Medicare Savings Program family size"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-512-0820",
        "https://www.hca.wa.gov/free-or-low-cost-health-care/i-help-others-apply-and-access-apple-health/medicare-savings-program-msp",
    )
    documentation = (
        "The applicant, co-resident spouse, dependents living with either, and "
        "their unborn children. For children without parent IDs, related "
        "dependents of a tax unit headed by the applicant or spouse proxy "
        "parentage. Reported monthly SSI school attendance takes precedence over "
        "annual full-time student status. Reported TANF receipt is available "
        "for the SPM unit. Override family "
        "size if individual cash assistance, attendance or parentage differs."
    )

    def formula(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        spouse = _ssi_established_spouse_indices(person, year, first, second)
        unborn = person("current_pregnancies", year)
        size = 1 + (spouse >= 0) + unborn + msp_spouse_value(unborn, spouse)
        student_age = parameters(
            period
        ).gov.ssa.ssi.eligibility.child.deeming_student_age_limit
        reported_attendance = person(
            "medicaid_ltss_is_ssi_regularly_attending_student", period
        )
        reported_month = person(
            "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", period
        )
        attending = reported_attendance | (
            person("is_full_time_student", year) & ~reported_month
        )
        age = person("monthly_age", period)
        child_limit = parameters(period).gov.states.wa.hca.msp.child_age_limit
        child_age = (age < child_limit) | (attending & (age < student_age))
        if not np.any(child_age):
            return size
        child = (
            child_age
            & ~_ssi_is_married(person, year)
            & ~receives_ssi_for_period(
                person, period, branch_name=person.simulation.branch_name
            )
            & ~(person("ssi", period) > 0)
            & ~person.spm_unit("is_tanf_enrolled", period)
        )
        has_links = has_parent_ids(person, year)
        may_presume = ~household_has_parent_ids(person, year) | unlinked_parent(
            person, year
        )
        may_claim = person("is_tax_unit_head_or_spouse", year) & may_presume
        dependent = person("is_tax_unit_dependent", year) & person(
            "is_related_to_head_or_spouse", year
        )
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        spouse_tax_unit = where(spouse >= 0, tax_unit[np.maximum(spouse, 0)], -1)
        rows = np.arange(person.count)
        for member in household_member_indices(person):
            safe = np.maximum(member, 0)
            linked = (first[safe] == rows) | (second[safe] == rows)
            linked_spouse = (spouse >= 0) & (
                (first[safe] == spouse) | (second[safe] == spouse)
            )
            presumed = dependent[safe] & (
                (may_claim & (tax_unit[safe] == tax_unit))
                | (
                    msp_spouse_value(may_claim, spouse)
                    & (tax_unit[safe] == spouse_tax_unit)
                )
            )
            counts = (
                (member >= 0)
                & (member != rows)
                & (member != spouse)
                & child[safe]
                & where(has_links[safe], linked | linked_spouse, presumed)
            )
            size = size + counts
        return size
