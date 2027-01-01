from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.gov.states.la.dcfs.fitap.income.la_fitap_countable_income import (
    fitap_military_pension,
)
from policyengine_us.variables.gov.states.la.dcfs.fitap.la_fitap_flat_grant import (
    _flat_grant_for_size,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class la_fitap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP eligible"
    documentation = (
        "Without current_pregnancy_month, pregnancy alone cannot qualify the family."
        " If every child gets SSI, a parent or another caretaker relative can "
        "qualify alone, with the children's parent IDs identifying the caretaker "
        "when another adult lives in the home."
        " Set is_related_to_head_or_spouse to false for a child who isn't "
        "related to the adults claiming the child."
    )
    definition_period = MONTH
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=100599",
        "https://public.powerdms.com/LADCFS/documents/400544",
        # C-121 and C-122-FITAP, effective October 1, 2017.
        "https://public.powerdms.com/LADCFS/documents/398424#page=2",
        # Printed pages 17 and 19–20.
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return _is_fitap_eligible(spm_unit, period, demographic_eligible)

    def formula_1997_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        # LAC 67:III.1221(A) covers children under 18 and 18-year-old students.
        on_ssi = person("la_fitap_ssi_recipient_excluded", period)
        included = ~on_ssi
        child = age < where(is_student, age_limit.student, age_limit.non_student)
        child_eligible = included & child
        manual_applies = (period.start.year, period.start.month) >= (2017, 10)
        if manual_applies:
            # C-121 excludes children receiving KCSP from the assistance unit.
            receives_kcsp = newest_entry(
                person, "la_fitap_receives_kinship_care_subsidy", period
            )
            child_eligible = child_eligible & ~receives_kcsp

        minimum_month = p.states.la.dcfs.fitap.eligibility.minimum_pregnancy_month
        pregnancy_eligible = (
            person("is_pregnant", period)
            & (person("current_pregnancy_month", period) >= minimum_month)
            & included
        )
        demographic_eligible = spm_unit.any(child_eligible | pregnancy_eligible)
        # FITAP manual C-122-FITAP, in force since October 1, 2017.
        if manual_applies:
            demographic_eligible = (
                demographic_eligible
                | _has_caretaker_of_ssi_children(
                    spm_unit, period, parameters, child, on_ssi, receives_kcsp
                )
            )
        return _is_fitap_eligible(spm_unit, period, demographic_eligible)


def _has_caretaker_of_ssi_children(
    spm_unit, period, parameters, child, on_ssi, receives_kcsp
):
    """Every child gets SSI and would be eligible without it, so a caretaker
    relative can be certified alone.

    A parent id settles who the caretaker is (stepparents have one too).
    Without ids it's the filers who carry a child related to them on their return.
    """
    person = spm_unit.members
    year = period.this_year
    lawful = person("is_citizen_or_legal_immigrant", year)
    # The child would have to be eligible without SSI (sections 1203, 1223).
    # Another child's later entry must not end this child's foster care.
    in_foster_care = newest_entry(person, "is_in_foster_care", period)
    ssi_child = child & on_ssi & lawful & ~in_foster_care & ~receives_kcsp
    named = linked_child_count(person, year, ssi_child) > 0
    has_named = person.spm_unit.any(named)
    # Without ids the filers have to be related to a child whom they claim.
    related = ssi_child & person("is_related_to_head_or_spouse", year)
    filer = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(related)
    caretaker = ~child & ~on_ssi & lawful & where(has_named, named, filer)
    # The grant's size counts everybody without SSI, so each of them has to
    # be a caretaker. Without ids an adult on SSI may be the child's parent.
    # Then no other relative can be certified.
    in_doubt = ~child & ~caretaker & (~on_ssi | ~has_named)
    # Without SSI the children and their income would count in the income test
    # (section 1229(E)), and so would support that an adult on SSI reports for
    # them (B-620-8).
    counted = child | ~on_ssi
    income = add(
        person,
        period,
        ["la_fitap_earned_income_after_disregard", "tanf_gross_unearned_income"],
    )
    income = income + fitap_military_pension(person, period) / MONTHS_IN_YEAR
    support = add(person, period, ["child_support_received"])
    p = parameters(period).gov
    if not p.states.la.dcfs.fitap.income.exclude_ssi_recipient_income:
        # Before B-620-49, count the excluded adult's unrestricted income
        # under LAC 67:III.1229(A)(27). Support is already counted above.
        restricted = {
            "social_security",
            "veterans_benefits",
            "child_support_received",
        }
        sources = [
            source
            for source in p.hhs.tanf.cash.income.sources.unearned
            if source not in restricted
        ]
        support = support + add(
            person, period, ["la_fitap_earned_income_after_disregard", *sources]
        )
    size = max_(spm_unit.sum(counted), 1).astype(int)
    limit = _flat_grant_for_size(size, period, parameters)
    meets_income_limit = spm_unit.sum(where(counted, income, support)) <= limit
    return (
        spm_unit.any(ssi_child)
        & spm_unit.any(caretaker)
        # C-122: each of them would be eligible without SSI.
        & ~spm_unit.any(child & ~ssi_child)
        & ~spm_unit.any(in_doubt)
        & meets_income_limit
    )


def _is_fitap_eligible(spm_unit, period, demographic_eligible):
    # Per LAC 67:III.1223: Must be US citizen or qualified alien
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )

    # Per LAC 67:III.1229: Countable income <= flat grant
    income_eligible = spm_unit("la_fitap_income_eligible", period)

    return demographic_eligible & immigration_eligible & income_eligible
