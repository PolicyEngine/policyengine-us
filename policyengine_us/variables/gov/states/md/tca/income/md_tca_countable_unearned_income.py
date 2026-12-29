from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class md_tca_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0903%20Unearned%20Income%2011.22.doc",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0907%20Income%20Calculation%20of%20Ineligible%20Member%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_unearned_income"])

    def formula_2022_11(spm_unit, period, parameters):
        # COMAR .06 C(12) and Manual 907.2 B exclude the SSI recipient's
        # own income. Support received for the children still belongs to them.
        person = spm_unit.members
        own, support = monthly_unearned(person, period, parameters)
        return spm_unit.sum(where(person("ssi", period) > 0, 0, own) + support)


def annual_cents(amount):
    # Restore whole cents only if they round-trip to the stored value.
    value = amount.astype(np.float64)
    cents = np.round(value * 100)
    return where((cents / 100).astype(amount.dtype) == amount, cents, value * 100)


def monthly_unearned(person, period, parameters):
    year = period.this_year
    # An explicit is_parent in another family can suppress its formula here.
    parent = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    child = (
        person("is_child", year) & ~person("is_tax_unit_head_or_spouse", year) & ~parent
    )
    # COMAR .13 C(1)(d). The record doesn't name the child, so treat a
    # parent's receipts as support for children in the unit.
    support = annual_cents(person("child_support_received", year)) * ~child
    divisor = 100 * MONTHS_IN_YEAR
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total += annual_cents(person(source, year))
    gross = "tanf_gross_unearned_income"
    if has_input_for_period(person.simulation, gross, period):
        # Core fills other people's rows with zero when one person enters
        # a total. Keep their source income in those rows.
        entered = person(gross, period)
        total = where(entered != 0, entered.astype(np.float64) * divisor, total)
    # Manual 903.3 drops monthly cents before the test and payment.
    return np.trunc((total - support) / divisor), np.trunc(support / divisor)
