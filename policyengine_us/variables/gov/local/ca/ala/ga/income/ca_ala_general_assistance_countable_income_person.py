from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga.eligibility.ca_ala_general_assistance_eligible_person import (
    capi_spouse_without_schedule,
)
from policyengine_us.variables.gov.states.ca.cdss.capi.ca_capi_person import (
    capi_amount,
)
from policyengine_us.variables.gov.states.ca.cdss.state_supplement._ca_state_supplement_rates import (
    ca_in_title_xix_facility,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def capi_in_month(person, month, parameters, status_allowed, has_monthly_age):
    """Return CAPI, whether it was entered and whether this month can count.

    For an age-based award, count calculated CAPI from the 65th birthday
    month. Use the person's monthly ages first, then their reported birth month.
    """
    year = month.this_year
    amount = person("ca_capi_person", month)
    entered = reported(person, "ca_capi_person", month)
    # One home's input suppresses the formula for every home in this month.
    unit_entered = person.spm_unit.any(entered)
    if np.any(entered) and not np.all(unit_entered):
        calculated = where(
            person("ca_capi_eligible_person", year),
            capi_amount(person, month, parameters),
            0,
        )
        amount = where(unit_entered, amount, calculated)
    aged_threshold = parameters(month).gov.ssa.ssi.eligibility.aged_threshold
    before_birthday = (
        reported(person, "social_security_birth_month", year)
        & ~has_monthly_age
        & (person("age", year) == aged_threshold)
        & (month.start.month < person("social_security_birth_month", year))
    )
    aged_blind_disabled = (
        ((person("age_in_month", month) >= aged_threshold) & ~before_birthday)
        | person("is_blind", month.this_year)
        | person("is_ssi_disabled", month.this_year)
        # Under 65 the award can't rest on age, so no birthday limits it
        | (person("age", month.this_year) < aged_threshold)
    )
    can_receive = entered | (status_allowed & aged_blind_disabled)
    return where(can_receive, amount, 0), entered, can_receive


def capi_received(person, period, parameters):
    """Each person's CAPI for the month, as far as the family receives it.

    ca_capi_person can be positive in a family that fails the resource test,
    and for a person whose status bars CAPI (WIC 18938). A family ca_capi
    entry sets the total. Without it only calculated payments require family
    eligibility. Keep payments that reconcile to the total or leave a
    balance for other recipients or missing eligible months. Otherwise
    scale the monthly amounts in proportion to the family total.
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity
    # WIC 18938. Exclude undocumented relatives before dividing the total.
    status = person("immigration_status", year)
    status_allowed = status != status.possible_values.UNDOCUMENTED
    periods = year.get_subperiods(MONTH)
    has_monthly_age = np.any(
        [reported(person, "monthly_age", month) for month in periods], axis=0
    )
    months = {
        month: capi_in_month(person, month, parameters, status_allowed, has_monthly_age)
        for month in periods
    }
    amount, entered_now, can_receive = months[period]
    computed = unit.sum(np.sum([value for value, _, _ in months.values()], axis=0))
    family_entry = reported(unit, "ca_capi", year)
    # GA 9-5-1.2 counts actual receipts even when a relative's savings
    # prevent the model from awarding CAPI to the family.
    reported_only = entered_now & ~unit.project(family_entry)
    total = where(
        family_entry,
        unit("ca_capi", year),
        unit("ca_capi_eligible", year) * computed,
    )
    share = np.zeros(unit.count)
    paid = computed > 0
    share[paid] = total[paid] / computed[paid]
    settled = (
        entered_now
        | unit.project(family_entry)
        | person("ca_ala_general_assistance_immigration_status_eligible", period)
    )
    in_proportion = amount * unit.project(share)
    # A reported payment belongs to that person. Share the balance equally
    # among eligible members with no entries, over each one's eligible months.
    entered = np.any([dated for _, dated, _ in months.values()], axis=0)
    own = unit.sum(
        np.sum(
            [value * dated for value, dated, _ in months.values()], axis=0, dtype=float
        )
    )
    # Compare whole cents before subtracting. An annual personal entry can
    # spread fractional cents across months, so sum those months first.
    family_cents = np.rint(unit("ca_capi", year).astype(np.float64) * 100)
    rest = (family_cents - np.rint(own * 100)) / 100
    eligible = person("ca_capi_eligible_person", year) & status_allowed
    other = ~entered & eligible
    # A relative's own income can exhaust CAPI. A personal entry suppresses
    # the formula for everyone that month, so check the underlying award.
    if np.any(family_entry & unit.any(entered) & unit.any(other) & (rest > 0)):
        other &= np.any(
            [capi_amount(person, month, parameters) > 0 for month in periods],
            axis=0,
        )
    recipients = unit.sum(other)
    balance = unit.project(rest / max_(recipients, 1))
    eligible_months = np.sum([can_rec for _, _, can_rec in months.values()], axis=0)
    monthly_rest = where(
        eligible_months == 0,
        balance / MONTHS_IN_YEAR,
        can_receive * balance / max_(eligible_months, 1),
    )
    by_entry = where(entered, amount * entered_now, other * monthly_rest)
    splits = family_entry & unit.any(entered) & (rest >= 0)
    # If every recipient has entries, only blank eligible months can take
    # the balance. GA rounds monthly, so give spare cents to the earliest
    # slots, in member order within each month.
    partial = splits & (rest > 0) & (recipients == 0)
    if np.any(partial):
        missing = [eligible & can_rec & ~dated for _, dated, can_rec in months.values()]
        slots = unit.sum(np.sum(missing, axis=0))
        splits &= ~partial | (slots > 0)
        cents, extra = np.divmod(np.rint(rest * 100), max_(slots, 1))
        index = period.start.month - 1
        before = unit.sum(np.sum(missing[:index], axis=0)) if index else 0
        rank = person.get_rank(unit, unit.members_position, missing[index])
        payment = unit.project(cents) + (rank < unit.project(extra - before))
        by_entry += unit.project(partial) * missing[index] * payment / 100
    allocated = where(unit.project(splits), by_entry, in_proportion)
    return where(reported_only, amount, where(settled, allocated, 0))


class ca_ala_general_assistance_countable_income_person(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Alameda County General Assistance countable income for each person"
    defined_for = "in_ala"
    reference = (
        # GA Regulations 9-4-1.1, income of both spouses.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=27",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
        # GA Regulations 9-5-1.14 and 9-5-1.56, unearned income and CAPI.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=30",
        # GA Regulations 9-5-1.78, "The income of an SSI/SSP spouse".
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=31",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance.countable_income
        income = add(person, period, p.sources)
        # Remove each rental loss before combining the income of a couple.
        income = income - min_(person("rental_income", period), 0)
        # GA 9-4-1.1 pools income only for spouses residing together.
        capi_resident = ca_in_title_xix_facility(person, period) & person(
            "ca_capi_eligible_person", period.this_year
        )
        income = income + where(
            capi_spouse_without_schedule(person, period) | capi_resident,
            0,
            capi_received(person, period, parameters),
        )
        receives_ssi_or_ssp = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("ca_state_supplement_person", period) > 0)
        )
        return income * ~receives_ssi_or_ssp
