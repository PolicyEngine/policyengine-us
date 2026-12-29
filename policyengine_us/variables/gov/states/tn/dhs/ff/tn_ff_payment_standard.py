from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    adult_parent,
    assistance_unit_size,
    is_dependent_child,
    is_caretaker,
    receives_ssi,
    unnamed_parent,
)


def met_age_in_2007(person, year):
    # Rule .20(1)(d)3. In the cutoff cohort, only an entered age
    # through June establishes a birthday by July 1. July alone cannot.
    cutoff_age = year.start.year - 1947
    qualifies = np.floor(person("age", year)) > cutoff_age
    for month in year.get_subperiods(MONTH)[:6]:
        entered = person("medicaid_ltss_monthly_age_explicit_marker", month)
        qualifies |= entered & (person("monthly_age", month) >= cutoff_age)
    return qualifies


class tn_ff_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.18%20Families%20First%20Authorization%20And%20Case%20Management.pdf#page=4",
        # PDF pages 24-27
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=24",
    )
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ff.payment
        unit_size = assistance_unit_size(spm_unit, period)
        capped_size = min_(unit_size, p.max_family_size)
        standard = p.standard_payment_amount[capped_size]

        age = spm_unit.members("age_in_month", period)
        caretaker = spm_unit.members("tn_ff_is_included_caretaker", period)
        person = spm_unit.members
        # Disability of a relative alone does not establish the full-time
        # care requirement in .20(1)(d)5.
        qualifies_person = (
            (age >= p.dgpa.age_threshold)
            | met_age_in_2007(person, period.this_year)
            | person("is_disabled", period.this_year)
        )
        has_caretaker = spm_unit.any(caretaker)
        all_qualify = has_caretaker & ~spm_unit.any(caretaker & ~qualifies_person)
        ssi_caretaker = is_caretaker(
            spm_unit.members, period, parameters
        ) & receives_ssi(spm_unit.members, period)
        child = is_dependent_child(person, period, parameters)
        parent = adult_parent(person, period, child)
        excluded_relative = (
            ~child
            & person("is_citizen_or_legal_immigrant", period.this_year)
            & ~receives_ssi(person, period)
            & ~person("tn_ff_is_assistance_unit_member", period)
        )
        possible = unnamed_parent(person, period, child, parent)
        relative_only = ~spm_unit.any(parent | possible) & spm_unit.any(
            excluded_relative
        )
        child_only = ~has_caretaker & (spm_unit.any(ssi_caretaker) | relative_only)
        qualifies = all_qualify | child_only
        supplement = p.dgpa.amount.calc(unit_size)
        return standard + where(qualifies, supplement, 0)
